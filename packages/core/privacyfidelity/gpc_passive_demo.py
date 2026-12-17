"""Separate loopback-only exercise for the passive observer. No public URL input."""

from __future__ import annotations

import json
import os
import sys
from contextlib import contextmanager
from itertools import product
from typing import Iterator

from playwright.sync_api import Browser, Route, sync_playwright

from .gpc_demo import GPC_INIT_SCRIPT
from .gpc_flow import ENCODINGS, Encoding
from .gpc_flow_fixture import _Handler, _serve
from .gpc_measurement import Role, schedule
from .gpc_passive import Counts, Decision, PassiveVisit, Scope, compare, require_private_mode
from .runtime import ROOT

EXPECTED: dict[str, Decision] = {
    "retained": "match_with_gpc",
    "omitted": "no_match_with_gpc",
    "longer_value": "no_match_with_gpc",
    "missing_cookie": "inconclusive",
    "no_request": "inconclusive",
    "no_baseline": "no_control",
    "unsupported": "inconclusive",
    "http_error": "inconclusive",
    "missing_header": "inconclusive",
}


def _html(endpoint: str, case: str, encoding: Encoding) -> bytes:
    # Only the fixture knows how to create a visitor value. The observer gets
    # neither a marker nor a label. Session cookie, no persistent browser profile.
    params = json.dumps([endpoint, case, encoding])
    return (
        """<!doctype html><meta charset=utf-8><title>Local test</title>
<link rel="icon" href="data:,"><script>
const [url, scenario, format] = """
        + params
        + """;
const gpc = navigator.globalPrivacyControl === true;
if (!(gpc && scenario === 'missing_cookie')) {
    document.cookie = 'pf_measure=' + crypto.randomUUID() + '; SameSite=Lax; Path=/';
}
const value = document.cookie.split('=')[1];
const data = {event:'view'};
if (value && scenario !== 'no_baseline' && !(gpc && scenario === 'omitted')) {
    data.client_id = value + (gpc && scenario === 'longer_value' ? '-more' : '');
}
async function send() {
    if (gpc && scenario === 'no_request') return;
    const options = {credentials:'omit', cache:'no-store', redirect:'error',
                     referrerPolicy:'no-referrer'};
    let target = url;
    if (gpc && scenario === 'unsupported') {
        options.method = 'POST';
        options.body = 'unsupported';
    } else if (format === 'query') {
        target += '?' + new URLSearchParams(data);
    } else if (format === 'form') {
        options.method = 'POST';
        options.body = new URLSearchParams(data);
    } else {
        options.method = 'POST';
        options.headers = {'Content-Type':'application/json'};
        options.body = JSON.stringify({events:[data]});
    }
    const response = await fetch(target,options);
    await response.text();
}
send().then(()=>document.title='done',()=>document.title='failed');
</script>"""
    ).encode()


@contextmanager
def _serve_page(case: str, fmt: Encoding) -> Iterator[Scope]:
    if case not in EXPECTED or fmt not in ENCODINGS:
        raise ValueError("Unknown fixture")

    class Publisher(_Handler):
        def do_GET(self) -> None:
            if self.path != "/":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                f"default-src 'none'; connect-src {sink}; img-src data:; script-src 'unsafe-inline'",
            )
            self.end_headers()
            self.wfile.write(_html(sink + "/event", case, fmt))

    class Receiver(_Handler):
        def receive(self) -> None:
            if self.headers.get("Origin") != source or self.path.partition("?")[0] != "/event":
                self.send_error(403)
                return
            fail = (
                case == "http_error"
                and self.command != "OPTIONS"
                and self.headers.get("Sec-GPC") == "1"
            )
            self.send_response(503 if fail else 204)
            self.send_header("Access-Control-Allow-Origin", source)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Sec-GPC")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

        do_GET = do_POST = do_OPTIONS = receive

    with _serve(Publisher) as source, _serve(Receiver) as local:
        sink = local.replace("127.0.0.1", "localhost")
        yield Scope(source, sink, "pf_measure")


def _visit(browser: Browser, role: Role, case: str, scope: Scope) -> Counts:
    on = role == "gpc_on"
    if scope.publisher.startswith("http://127.0.0.1:") and scope.recipient.startswith(
        "http://localhost:"
    ):
        context = browser.new_context(
            service_workers="block",
            accept_downloads=False,
            extra_http_headers={"Sec-GPC": "1"} if on and case != "missing_header" else None,
        )
        try:

            def local_only(route: Route) -> None:
                req = route.request
                if (req.url == scope.publisher + "/" and req.method == "GET") or (
                    req.url.partition("?")[0] == scope.recipient + "/event"
                    and req.method in ("POST", "GET", "OPTIONS")
                ):
                    route.continue_()
                else:
                    route.abort("blockedbyclient")

            context.route("**/*", local_only)
            if on:
                context.add_init_script(GPC_INIT_SCRIPT)
            page = context.new_page()
            page.set_default_timeout(5000)
            with PassiveVisit(page, scope, role) as observer:
                page.goto(scope.publisher + "/", wait_until="domcontentloaded")
                page.wait_for_function("['done','failed'].includes(document.title)")
                if page.title() != "done":
                    raise ValueError("Local event failed.")
                return observer.finish()
        finally:
            context.close()
    raise ValueError("Local origins only")


def run() -> dict[str, object]:
    require_private_mode()
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / ".browsers"))
    rows = []
    cells = list(product(ENCODINGS, EXPECTED))
    orders = schedule(len(cells), 20261216, 1)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, chromium_sandbox=True)
        try:
            for (fmt, case), order in zip(cells, orders, strict=True):
                with _serve_page(case, fmt) as scope:
                    visits = tuple(_visit(browser, r, case, scope) for r in order)
                rows.append(
                    dict(
                        encoding=fmt,
                        scenario=case,
                        decision=compare(visits),
                        visits=[v.model_dump() for v in visits],
                    )
                )
        finally:
            browser.close()
    return dict(
        protocol="passive-local-v1",
        trials=rows,
        expected_decisions=sum(row["decision"] == EXPECTED[str(row["scenario"])] for row in rows),
    )


def main() -> int:
    if len(sys.argv) != 1:
        print("This local exercise accepts no arguments.", file=sys.stderr)
        return 2
    try:
        report = run()
        print(json.dumps(report, indent=2))
        return 0 if report["expected_decisions"] == len(EXPECTED) * len(ENCODINGS) else 1
    except Exception:
        print("Local exercise incomplete. Diagnostics suppressed.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
