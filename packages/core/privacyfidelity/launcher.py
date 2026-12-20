"""Start the loopback workspace on a socket owned by this process."""

import os
import socket
import threading
import webbrowser
from pathlib import Path

import uvicorn

from .policy_api import WEB, create_app
from .runtime import configure_browser


def start(port: int, open_browser: bool) -> None:
    if not (WEB / "index.html").is_file():
        raise ValueError("Missing bundled interface")
    if port and not 1024 <= port <= 65535:
        raise ValueError("Port out of bounds")
    configure_browser()
    data = Path.home() / ".privacyfidelity"
    data.mkdir(mode=0o700, exist_ok=True)
    os.chdir(data)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", port))
        actual = listener.getsockname()[1]
        url = f"http://127.0.0.1:{actual}/?mode=lab"
        server = uvicorn.Server(
            uvicorn.Config(
                create_app(session_cookie=f"pf_session_{actual}"),
                access_log=False,
                proxy_headers=False,
                log_level="warning",
            )
        )
        print(f"Open {url}\nKeep this window open. Press Ctrl+C to stop.", flush=True)

        def launch() -> None:
            for _ in range(150):
                if server.started:
                    webbrowser.open(url)
                    return
                if server.should_exit:
                    return
                threading.Event().wait(0.1)

        if open_browser:
            threading.Thread(target=launch, daemon=True).start()
        server.run(sockets=[listener])
