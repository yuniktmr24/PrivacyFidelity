"""Owned two-origin GPC calibration. No caller-supplied URLs, values or payload logs."""

from __future__ import annotations

import json
import os
import secrets
from contextlib import contextmanager
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Iterator
from urllib.parse import urlencode, urlsplit

from playwright.sync_api import Browser, Error, Route, sync_playwright

from .gpc_demo import GPC_INIT_SCRIPT
from .gpc_flow import Case, Encoding, Experiment, Fields, Trial, Visit, classify, detect, matrix
from .gpc_measurement import Role
from .runtime import ROOT


def _html(destination: str, case: Case, encoding: Encoding, uid: str, email: str) -> bytes:
    # Only generated, URL-safe fixture values are interpolated. Always contact the sink.
    params = json.dumps([destination, case, encoding, uid, email])
    return (
        """<!doctype html><meta charset="utf-8"><title>Local field test</title>
<link rel="icon" href="data:,"><script>
const [sink, variant, format, uid, email] = """
        + params
        + """;
const on = navigator.globalPrivacyControl === true;
const fields = {event: 'view'};
if (variant === 'decoy') {
    fields.visitor = uid + '-extra';
    fields.contact = email + '.extra';
} else {
    if (!on || variant === 'retain_both' || variant === 'retain_id') fields.visitor = uid;
    if (!on || variant === 'retain_both') fields.contact = email;
}
const options = {credentials: 'omit', redirect: 'error', referrerPolicy: 'no-referrer'};
let url = sink;
if (format === 'query') {
    url += '?' + new URLSearchParams(fields);
} else {
    options.method = 'POST';
    if (format === 'form') {
        options.body = new URLSearchParams(fields);
    } else {
        options.headers = {'Content-Type': 'application/json'};
        options.body = JSON.stringify({events: [fields]});
    }
}
fetch(url, options).then(response => {
    document.title = response.status === 204 ? 'complete' : 'failed';
}).catch(() => { document.title = 'failed'; });
</script>"""
    ).encode()


def _receipt(encoding: Encoding, body: bytes, uid: str, email: str) -> Fields | None:
    """Independent receiver oracle: compare entire wire bytes to a finite message set."""
    for visitor, contact in (
        (uid, email),
        (uid, ""),
        ("", email),
        ("", ""),
        (uid + "-extra", email + ".extra"),
    ):
        event = {"event": "view"}
        if visitor:
            event["visitor"] = visitor
        if contact:
            event["contact"] = contact
        if encoding == "json":
            expected = json.dumps({"events": [event]}, separators=(",", ":"))
        else:
            expected = urlencode(event)
        if body == expected.encode():
            return Fields(visitor_id=visitor == uid, email=contact == email)
    return None


def _signal(value: str | None) -> bool | None:
    return False if value is None else True if value == "1" else None


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass  # The request line could contain a synthetic value.


@contextmanager
def _serve(handler: type[_Handler]) -> Iterator[str]:
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def visit(browser: Browser, role: Role, case: Case, encoding: Encoding) -> Visit:
    uid = "pf-" + secrets.token_hex(16)
    email = secrets.token_hex(16) + "@example.invalid"
    documents: list[bool | None] = []
    receipts: list[tuple[bool | None, Fields | None]] = []
    observations: list[Fields | None] = []
    blocked = False
    method = "GET" if encoding == "query" else "POST"

    class Page(_Handler):
        def do_GET(self) -> None:
            if self.path != "/":
                self.send_error(404)
                return
            documents.append(_signal(self.headers.get("Sec-GPC")))
            content = _html(endpoint, case, encoding, uid, email)
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                f"default-src 'none'; script-src 'unsafe-inline'; connect-src {sink}; img-src data:",
            )
            self.end_headers()
            self.wfile.write(content)

    class Receiver(_Handler):
        def respond(self) -> None:
            if self.headers.get("Origin") != origin or urlsplit(self.path).path != "/collect":
                self.send_error(403)
                return
            if self.command != "OPTIONS":
                size = self.headers.get("Content-Length", "0")
                if (
                    self.command != method
                    or not size.isdigit()
                    or len(size) > 4
                    or int(size) > 4096
                ):
                    self.send_error(400)
                    return
                raw = (
                    urlsplit(self.path).query.encode()
                    if method == "GET"
                    else self.rfile.read(int(size))
                )
                receipts.append(
                    (_signal(self.headers.get("Sec-GPC")), _receipt(encoding, raw, uid, email))
                )
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Sec-GPC")
            self.end_headers()

        do_GET = do_POST = do_OPTIONS = respond

    with _serve(Receiver) as sink, _serve(Page) as origin:
        endpoint = sink + "/collect"

        def gate(route: Route) -> None:
            nonlocal blocked
            req = route.request
            if req.method == "GET" and req.url == origin + "/":
                route.continue_()
                return
            if req.url.partition("?")[0] == endpoint and req.method in (method, "OPTIONS"):
                if req.method == method:
                    data = (
                        urlsplit(req.url).query.encode()
                        if method == "GET"
                        else req.post_data_buffer or b""
                    )
                    observations.append(detect(encoding, data, uid, email))
                route.continue_()
                return
            blocked = True
            route.abort("blockedbyclient")

        send_header = role == "gpc_on" and case != "missing_header"
        context = browser.new_context(
            service_workers="block",
            accept_downloads=False,
            extra_http_headers={"Sec-GPC": "1"} if send_header else None,
        )
        page_signal = None
        done = False
        try:
            context.route("**/*", gate)
            if role == "gpc_on":
                context.add_init_script(GPC_INIT_SCRIPT)
            page = context.new_page()
            page.set_default_timeout(5000)
            response = page.goto(origin + "/", wait_until="domcontentloaded")
            page.wait_for_function("['complete','failed'].includes(document.title)")
            page_signal = page.evaluate("""() => {
                const v = navigator.globalPrivacyControl;
                return v === true ? true : (v === false || v === undefined) ? false : null;
            }""")
            done = (
                response is not None
                and response.status == 200
                and page.url == origin + "/"
                and page.title() == "complete"
            )
        except Error:
            # Do not propagate Playwright diagnostics containing full request URLs.
            done = False
        finally:
            context.close()
    unique = len(documents) == len(receipts) == len(observations) == 1
    return Visit(
        role=role,
        document_header=documents[0] if len(documents) == 1 else None,
        page_signal=page_signal,
        completed=done and unique and not blocked,
        receiver_header=receipts[0][0] if len(receipts) == 1 else None,
        browser=observations[0] if len(observations) == 1 else None,
        receiver=receipts[0][1] if len(receipts) == 1 else None,
    )


def run() -> Experiment:
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / ".browsers"))
    started = datetime.now(UTC).isoformat()
    trials = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, chromium_sandbox=True)
            try:
                version = browser.version
                for encoding, case, order in matrix():
                    visits = tuple(visit(browser, role, case, encoding) for role in order)
                    trials.append(
                        Trial(encoding=encoding, case=case, visits=visits, verdict=classify(visits))
                    )
            finally:
                browser.close()
    except Error:
        raise ValueError("Could not complete local field calibration.") from None
    return Experiment(
        browser_version=version,
        started_utc=started,
        finished_utc=datetime.now(UTC).isoformat(),
        trials=tuple(trials),
    )
