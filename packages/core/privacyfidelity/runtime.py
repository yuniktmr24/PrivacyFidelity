"""Bounded browser adapter for the bundled, owned synthetic fixture only."""
from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from threading import Thread
from typing import Iterator, Literal
from urllib.parse import urlsplit

from playwright.sync_api import BrowserContext, Page, Route, sync_playwright

from .contracts import POLICY_TEXT, CookieMetadata, Experiment, Observation

ROOT = Path(__file__).resolve().parents[3]


def configure_browser() -> None:
    """Honor explicit overrides and old checkout installs, otherwise use Playwright defaults."""
    if (ROOT / "pyproject.toml").is_file() and (ROOT / ".browsers").is_dir():
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / ".browsers"))


LIMITATIONS = [
    "Cookie snapshots can miss transient writes between observations.",
    "Purpose classification is supplied by the owned synthetic fixture manifest.",
    "No server-side behavior or legal compliance is established.",
]


@contextmanager
def fixture_server(mode: Literal["correct", "fault"]) -> Iterator[str]:
    if mode not in ("correct", "fault"):
        raise ValueError("unsupported fixture mode")
    page = files("privacyfidelity").joinpath("fixtures/consent.html").read_text(encoding="utf-8")
    body = page.replace("__POLICY__", POLICY_TEXT).replace(
        "__FAULTY__", "true" if mode == "fault" else "false"
    ).encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path != "/":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _snapshot(context: BrowserContext, page: Page, experiment: Experiment,
              run_id: str, phase: Literal["initial", "post_action", "window_end"]) -> Observation:
    state = page.locator("#consent").inner_text(timeout=1000)
    if state not in ("unset", "accepted", "rejected"):
        state = "unknown"
    expected = "unset" if phase == "initial" or experiment.arm == "no_action" else {
        "accept": "accepted", "reject": "rejected"
    }[experiment.arm]
    cookies = []
    for cookie in context.cookies():
        name = cookie["name"]
        known_name: Literal["pf_ad", "pf_essential"]
        if name == "pf_ad":
            known_name = "pf_ad"
        elif name == "pf_essential":
            known_name = "pf_essential"
        else:
            continue
        cookies.append(CookieMetadata(
            name=known_name, category="advertising" if name == "pf_ad" else "essential",
            secure=cookie["secure"], http_only=cookie["httpOnly"], same_site=cookie["sameSite"],
        ))
    provisional = Observation.model_construct(
        id=f"{run_id}-{experiment.id}-{phase}", provenance="owned-fixture-browser-observation",
        experiment_id=experiment.id, arm=experiment.arm, run_id=run_id,
        event_time=datetime.now(timezone.utc), phase=phase,
        cookies=sorted(cookies, key=lambda c: c.name), consent_state=state,
        consent_verified=state == expected, capture_complete=True,
        limitations=list(LIMITATIONS), artifact_hash="0" * 64,
    )
    payload = provisional.model_dump()
    payload["artifact_hash"] = provisional.payload_hash()
    return Observation.model_validate(payload)


def _video_caption(page: Page, text: str) -> None:
    """Presentation-only overlay on the owned fixture; never supplies oracle evidence."""
    page.evaluate("""text => {
      let label = document.getElementById('pf-recording-caption');
      if (!label) {
        label = document.createElement('div'); label.id = 'pf-recording-caption';
        label.style.cssText = 'position:fixed;bottom:24px;left:24px;right:24px;padding:18px;background:#15313e;color:white;font:18px system-ui;border-radius:10px;pointer-events:none;z-index:9999';
        document.body.appendChild(label);
        document.addEventListener('click', event => {
          const ring = document.createElement('div');
          ring.style.cssText = 'position:fixed;width:48px;height:48px;border:4px solid #df5728;border-radius:50%;background:#ffb34766;pointer-events:none;z-index:9998';
          ring.style.left = (event.clientX - 28) + 'px';
          ring.style.top = (event.clientY - 28) + 'px';
          document.body.appendChild(ring); setTimeout(() => ring.remove(), 1000);
        });
      }
      label.textContent = text;
    }""", text)


def run_fixture(experiments: list[Experiment], mode: Literal["correct", "fault"],
                run_id: str, video_dir: Path | None = None) -> tuple[list[Observation], list[str], str]:
    """Reject invalid plans before launch; return sanitized failures without raw traces."""
    if mode not in ("correct", "fault") or not run_id or len(experiments) > 3 or not experiments:
        raise ValueError("invalid bounded fixture run")
    # Revalidation rejects model_construct/model_copy bypasses at the execution boundary.
    plans = [Experiment.model_validate(e.model_dump()) for e in experiments]
    if len({e.id for e in plans}) != len(plans) or len({e.arm for e in plans}) != len(plans):
        raise ValueError("duplicate fixture experiment or arm")
    observations: list[Observation] = []
    failures: list[str] = []
    browser_version = "unavailable"
    configure_browser()
    try:
        with fixture_server(mode) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, chromium_sandbox=True)
            browser_version = browser.version
            try:
                for experiment in plans:
                    context = browser.new_context(
                        service_workers="block", accept_downloads=False,
                        viewport={"width": 960, "height": 640},
                        record_video_dir=video_dir,
                        record_video_size={"width": 960, "height": 640} if video_dir else None,
                    )
                    page = None
                    try:
                        def gate(route: Route) -> None:
                            parsed = urlsplit(route.request.url)
                            if (parsed.scheme + "://" + parsed.netloc == origin
                                    and parsed.path == "/" and not parsed.query
                                    and route.request.method == "GET"):
                                route.continue_()
                            else:
                                route.abort("blockedbyclient")

                        context.route("**/*", gate)
                        context.route_web_socket("**/*", lambda websocket: websocket.close())
                        page = context.new_page()
                        page.set_default_timeout(3000)
                        page.set_default_navigation_timeout(5000)
                        page.goto(origin + "/", wait_until="load")
                        observations.append(_snapshot(context, page, experiment, run_id, "initial"))
                        if video_dir is not None:
                            _video_caption(page, "Recording guide: " + (
                                "No action scenario — no click will be performed."
                                if experiment.arm == "no_action" else
                                f"{experiment.arm.capitalize()} scenario — consent starts unset."))
                            page.wait_for_timeout(1200)
                        if experiment.arm != "no_action":
                            if video_dir is not None:
                                target = page.locator("#" + experiment.arm)
                                target.evaluate("el => el.style.outline = '4px solid #df5728'")
                                target.hover()
                                _video_caption(page, f"Recording guide: clicking {experiment.arm} advertising cookies next.")
                                page.wait_for_timeout(800)
                            page.locator("#" + experiment.arm).click()
                            observations.append(_snapshot(context, page, experiment, run_id, "post_action"))
                        page.wait_for_timeout(experiment.observation_ms)
                        observations.append(_snapshot(context, page, experiment, run_id, "window_end"))
                        if video_dir is not None:
                            _video_caption(page, "Recording guide: snapshots captured. Consent displayed above. "
                                           "Inspect cookie evidence in the report.")
                            page.wait_for_timeout(2000)
                    except Exception:
                        failures.append(f"{experiment.id}: bounded fixture execution failed; details suppressed")
                    finally:
                        context.close()
                        if video_dir is not None and page is not None and page.video is not None:
                            page.video.save_as(video_dir / f"{experiment.arm}.webm")
                            page.video.delete()
            finally:
                browser.close()
    except Exception:
        failures.append("Fixture runtime unavailable or browser launch failed; details suppressed")
    return observations, failures, browser_version
