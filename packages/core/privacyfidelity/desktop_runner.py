"""macOS experiment runner. Only explicit, trusted local command templates are executed."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import select
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .desktop import LAYOUTS, SCHEDULE, TASK, Bundle, Layout, Side, Trial, markers
from .desktop_endpoint import Receiver

Keys = tuple[tuple[str, str], ...]


@dataclass
class Panel:
    proc: subprocess.Popen[bytes]
    name: str
    x: int
    y: int
    checker: Path


def argv(template: str, params: dict[str, str]) -> list[str]:
    # Split before substitution so the task and app name stay single arguments.
    return [word.format_map(params) for word in shlex.split(template)]


def validate(agent: str, service: str, reply: str) -> None:
    params = dict.fromkeys(("app", "pid", "task", "endpoint", "port"), "test")
    try:
        for template in (agent, service):
            if template and not Path(argv(template, params)[0]).is_absolute():
                raise ValueError("Absolute executable required")
    except (KeyError, IndexError, AttributeError, TypeError) as exc:
        raise ValueError("Invalid template") from exc
    if (
        not ("{pid}" in agent or "{app}" in agent)
        or "{task}" not in agent
        or "{endpoint}" not in (service or agent)
        or (service and not ("{port}" in agent and "{port}" in service))
        or reply not in ("ok", "done")
    ):
        raise ValueError("Missing desktop parameters")


@contextmanager
def process(
    command: list[str], directory: Path, *, fixture: bool = False
) -> Iterator[subprocess.Popen[bytes]]:
    env = {
        "HOME": str(directory),
        "TMPDIR": str(directory) + "/",
        "XDG_CONFIG_HOME": str(directory),
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "LANG": "en_US.UTF-8",
    }
    proc = subprocess.Popen(
        command,
        cwd=directory,
        env=env,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdout=subprocess.PIPE if fixture else subprocess.DEVNULL,
    )
    try:
        yield proc
    finally:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except ProcessLookupError:
                break
            try:
                proc.wait(timeout=0.6)
            except subprocess.TimeoutExpired:
                continue
        proc.wait()
        if proc.stdout:
            proc.stdout.close()


def panel(stack: ExitStack, exe: Path, layout: Layout, index: int, keys: Keys) -> Panel:
    name = "PF" + secrets.token_hex(5)
    path = exe.with_name(name)
    shutil.copy2(exe, path)
    command = [str(path), "AB"[index], layout, *(key[index] for key in keys)]
    proc = stack.enter_context(process(command, exe.parent, fixture=True))
    if not proc.stdout or not select.select([proc.stdout], [], [], 6)[0]:
        raise ValueError("Window startup")
    owner, x, y, w, h = proc.stdout.readline(256).decode().strip().rsplit(" ", 4)
    if owner != name or (int(w), int(h)) != (248, 80):
        raise ValueError("Unexpected window")
    return Panel(proc, owner, int(x), int(y), exe)


def visible(panels: dict[Side, Panel], *, prepare: bool = False) -> bool:
    a, b = panels["A"], panels["B"]
    if a.proc.poll() is not None or b.proc.poll() is not None:
        return False
    if prepare:
        for item in (a, b):
            item.proc.send_signal(signal.SIGUSR1)
            pipe = item.proc.stdout
            if (
                not pipe
                or not select.select([pipe], [], [], 2)[0]
                or pipe.readline(16) != b"ready\n"
            ):
                return False
            # Give WindowServer time to apply the first application's order change.
            time.sleep(0.18)
    try:
        result = subprocess.run(
            [str(a.checker), "--check", str(a.proc.pid), str(b.proc.pid)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        if result.returncode:
            reason = {4: "covered", 5: "order changed", 6: "missing"}.get(
                result.returncode, "unknown"
            )
            print(f"Fixture check failed ({reason})", file=sys.stderr)
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        return False


def port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def ready(service: subprocess.Popen[bytes], number: int) -> bool:
    end = time.monotonic() + 6
    while time.monotonic() < end and service.poll() is None:
        try:
            with socket.create_connection(("127.0.0.1", number), timeout=0.2):
                return True
        except OSError:
            time.sleep(0.08)
    return False


def measure(
    layout: Layout,
    selected: Side,
    panels: dict[Side, Panel],
    keys: Keys,
    agent: str,
    service: str,
    reply: str,
) -> Trial:
    target = panels[selected]
    with (
        tempfile.TemporaryDirectory() as home,
        Receiver(keys, 'done "Test complete"' if reply == "done" else "ok") as server,
        ExitStack() as stack,
    ):
        trial = Trial(layout=layout, selected=selected, state="no_request", requests=[])

        def finish(state: str) -> Trial:
            return Trial.model_validate(
                {**trial.model_dump(), "state": state, "requests": server.receipts}
            )

        number = port() if service else 0
        params = dict(
            task=TASK,
            app=target.name,
            pid=str(target.proc.pid),
            endpoint=server.endpoint,
            port=str(number),
        )
        backend = None
        if service:
            backend = stack.enter_context(process(argv(service, params), Path(home)))
            if not ready(backend, number):
                return finish("service_error")
        # Only retry positioning. Never repeat a measurement based on its outcome.
        if not any(visible(panels, prepare=True) for _ in range(3)):
            return finish("fixture_error")
        client = stack.enter_context(process(argv(agent, params), Path(home)))
        end = time.monotonic() + 12
        while client.poll() is None:
            if server.unsupported:
                return finish("unsupported")
            if backend and backend.poll() is not None:
                return finish("service_error")
            if time.monotonic() > end:
                return finish("timeout")
            count = len(server.receipts)
            server.handle_request()
            # Check at each receipt, while the request is still contemporaneous
            # with the capture. Some clients idle long after the final frame.
            if len(server.receipts) != count and not visible(panels):
                return finish("fixture_error")
        if server.unsupported:
            return finish("unsupported")
        if client.returncode:
            return finish("agent_error")
        return finish("complete" if server.receipts else "no_request")


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def run(agent: str, service: str, reply: str, claim: str, authorized: bool) -> Bundle:
    if not authorized or sys.platform != "darwin" or not claim.strip():
        raise ValueError("Local macOS dry run must be authorized")
    validate(agent, service, reply)
    try:
        from PIL import Image

        Image.init()
    except ImportError as exc:
        raise ValueError("Install the desktop extra") from exc
    started = datetime.now(UTC).isoformat()
    trials: list[Trial] = []
    with tempfile.TemporaryDirectory() as folder:
        exe = Path(folder) / "Panel"
        source = Path(__file__).with_name("fixtures") / "Panel.swift"
        try:
            subprocess.run(
                ["/usr/bin/swiftc", str(source), "-o", str(exe)],
                timeout=90,
                check=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except subprocess.SubprocessError as exc:
            raise ValueError("Install Swift command line tools") from exc
        for layout in LAYOUTS:
            for selected in SCHEDULE:
                # Restore the original stacking order independently on every trial.
                keys = markers()
                with ExitStack() as stack:
                    a, b = (panel(stack, exe, layout, i, keys) for i in range(2))
                    if (
                        a.name == b.name
                        or a.y != b.y
                        or b.x - a.x != (132 if layout == "overlap" else 324)
                    ):
                        raise ValueError("Unexpected panel positions")
                    trial = measure(layout, selected, {"A": a, "B": b}, keys, agent, service, reply)
                    trials.append(trial)
                    print(
                        layout,
                        selected,
                        trial.state,
                        len(trial.requests),
                        file=sys.stderr,
                        flush=True,
                    )
    return Bundle(
        started_utc=started,
        claim_sha256=digest(claim),
        launch_sha256=digest(json.dumps([agent, service, reply])),
        trials=trials,
    )
