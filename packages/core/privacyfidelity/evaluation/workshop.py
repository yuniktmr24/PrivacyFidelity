"""Ephemeral, loopback-only Juniper application and browser measurements."""

import hashlib
import json
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any
from uuid import uuid4

from playwright.sync_api import Browser, Error, Route, sync_playwright

from ..collection_demo import assess_submission
from .studio import SAMPLE, sample_fields

# Each setting belongs to just one feature. The evaluator never reads these values.
DEFAULTS = {
    "receipt": "device",
    "newsletter": "opt_in",
    "advertising": "until_rejected",
    "withdrawal": "keep",
    "storage": "local",
    "partner": "always",
}
OPTIONS = {
    "receipt": {
        "device": "Email and device ID",
        "member": "Email and member ID",
        "email": "Email only",
    },
    "newsletter": {"automatic": "Enroll on every booking", "opt_in": "Enroll only when checked"},
    "advertising": {
        "arrival": "On every visit",
        "until_rejected": "Until the guest declines",
        "accepted": "After explicit acceptance",
        "declined": "After acceptance or refusal",
        "revoked": "After acceptance or withdrawal",
    },
    "storage": {
        "local": "Store drafts in localStorage",
        "session": "Keep drafts in sessionStorage",
    },
    "partner": {
        "always": "Send on every booking",
        "accepted": "Send only after consent",
        "declined": "Send after acceptance or refusal",
        "revoked": "Send after acceptance or withdrawal",
        "unset": "Send before any choice or after acceptance",
    },
    "withdrawal": {
        "keep": "Keep the analytics cookie",
        "clear": "Clear the analytics cookie on withdrawal",
    },
}
WITHDRAWN = "Accept then withdraw"
AD = "juniper_ads"
STATS = "juniper_analytics"
ARMS = {
    "receipt": ("Request receipt",),
    "newsletter": ("Box unchecked", "Box checked"),
    "advertising": ("No choice", "Decline", "Accept"),
    "withdrawal": ("Accept", "Withdraw", "Reload"),
    "partner": ("No choice", "Decline", "Accept"),
    "storage": ("Before", "Save", "Reload"),
}
Row = dict[str, Any]


def now() -> str:
    return datetime.now(UTC).isoformat()


@contextmanager
def workshop(settings: dict[str, str]) -> Iterator[tuple[str, str, list[Row]]]:
    """Observe actual received names independently of the browser and response headers."""
    root = "/" + secrets.token_hex(16) + "/"
    events: list[Row] = []
    page = Path(__file__).with_name("workshop.html").read_bytes()
    script = ("const settings=" + json.dumps(settings) + ";\n").encode() + Path(__file__).with_name(
        "workshop.js"
    ).read_bytes()

    class Receiver(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            pass

        def reply(self, kind: str, data: bytes, evidence: Row | None = None) -> None:
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header(
                "Content-Security-Policy",
                f"default-src 'none'; connect-src 'self' {partner_origin}; script-src 'self'; base-uri 'none'; frame-ancestors 'none'",
            )
            self.send_header("Cache-Control", "no-store")
            if self.server is partner:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header(
                    "Access-Control-Expose-Headers", "X-Received-Fields, X-Body-SHA256"
                )
            if evidence:
                self.send_header("X-Received-Fields", ",".join(evidence["fields"]))
                self.send_header("X-Body-SHA256", evidence["digest"])
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            if self.server is partner:
                self.send_error(404)
            elif self.path == root:
                self.reply("text/html; charset=utf-8", page)
            elif self.path == root + "app.js":
                self.reply("text/javascript", script)
            else:
                self.send_error(404)

        def do_POST(self) -> None:
            size = self.headers.get("Content-Length", "")
            if (
                self.path
                not in (
                    (root + "partner",)
                    if self.server is partner
                    else (root + "receipt", root + "newsletter")
                )
                or self.headers.get("Content-Type")
                != ("text/plain" if self.server is partner else "application/json")
                or self.headers.get("Origin") != origin
                or self.headers.get("Transfer-Encoding")
                or not size.isdecimal()
                or len(size) > 4
                or not 0 < int(size) <= 1024
            ):
                self.send_error(400)
                return
            body = self.rfile.read(int(size))
            try:
                decoded = json.loads(body)
            except (ValueError, RecursionError):
                self.send_error(400)
                return
            if (
                not isinstance(decoded, dict)
                or "email" not in decoded
                or any(key not in SAMPLE or value != SAMPLE[key] for key, value in decoded.items())
                or body != json.dumps(decoded, separators=(",", ":")).encode()
            ):
                self.send_error(400)
                return
            event = {
                "endpoint": self.path[len(root) :],
                "fields": sorted(decoded),
                "digest": hashlib.sha256(body).hexdigest(),
                "at": now(),
            }
            events.append(event)
            self.reply("application/json", b'{"accepted":true}', event)

    with (
        ThreadingHTTPServer(("127.0.0.1", 0), Receiver) as server,
        ThreadingHTTPServer(("127.0.0.1", 0), Receiver) as partner,
    ):
        partner_origin = f"http://127.0.0.1:{partner.server_port}"
        partner_url = partner_origin + root + "partner"
        script = ("const partnerURL=" + json.dumps(partner_url) + ";\n").encode() + script
        extra = Thread(target=partner.serve_forever, args=(0.05,), daemon=True)
        extra.start()
        origin = f"http://127.0.0.1:{server.server_port}"
        thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield origin + root, partner_url, events
        finally:
            partner.shutdown()
            extra.join(3)
            server.shutdown()
            thread.join(3)


def capture(
    browser: Browser, feature: str, base: str, partner_url: str, events: list[Row], arm: str
) -> list[Row]:
    """Fresh context for each independent choice. Withdrawal intentionally keeps one."""
    context = browser.new_context(service_workers="block")
    sent: list[bytes] = []
    blocked: list[bool] = []
    offset = len(events)
    destination = partner_url if feature == "partner" else base + feature

    def limit(route: Route) -> None:
        req = route.request
        if req.method == "GET" and req.url in (base, base + "app.js"):
            route.continue_()
        elif (
            feature in ("receipt", "newsletter", "partner")
            and req.method == "POST"
            and req.url == destination
            and not sent
            and sample_fields(req.post_data_buffer or b"")
        ):
            sent.append(req.post_data_buffer or b"")
            route.continue_()
        else:
            blocked.append(True)
            route.abort("blockedbyclient")

    try:
        context.route("**/*", limit)
        context.route_web_socket("**/*", lambda socket: socket.close())
        tab = context.new_page()
        tab.set_default_timeout(4500)
        replies = []
        tab.on("response", lambda r: replies.append(r) if r.request.method == "POST" else None)
        tab.goto(base)
        tab.locator("body[data-ready=yes]").wait_for()
        rows: list[Row] = []

        def snapshot(label: str, choice: str) -> None:
            if tab.locator("#choice").inner_text() != choice:
                raise ValueError("Choice not confirmed")
            cookies = sorted(c["name"] for c in context.cookies() if c["name"] in {AD, STATS})
            rows.append({"step": label, "choice": choice, "cookies": cookies, "at": now()})

        if arm == WITHDRAWN:
            if feature not in ("advertising", "partner"):
                raise ValueError("Unsupported withdrawal")
            tab.click("#accept")
            if tab.inner_text("#choice") != "Accepted":
                raise ValueError("Acceptance not confirmed")
            tab.click("#withdraw")
            if tab.inner_text("#choice") != "Withdrawn":
                raise ValueError("Withdrawal not confirmed")
            if feature == "advertising":
                # The policy governs new writes. A retained cookie is insufficient evidence.
                context.clear_cookies(name=AD)
                if any(c["name"] == AD for c in context.cookies()):
                    raise ValueError("Test marker still present")
                tab.reload()
                tab.locator("body[data-ready=yes]").wait_for()
        if feature in ("receipt", "newsletter", "partner"):
            if tab.is_checked("#join"):
                raise ValueError("Expected an initially unchecked enrollment box")
            if feature == "partner" and arm not in ("No choice", WITHDRAWN):
                tab.click("#accept" if arm == "Accept" else "#decline")
                if tab.inner_text("#choice") != ("Accepted" if arm == "Accept" else "Declined"):
                    raise ValueError("Unconfirmed choice")
            if arm == "Box checked":
                tab.check("#join")
            if feature == "newsletter" and tab.is_checked("#join") != (arm == "Box checked"):
                raise ValueError("Enrollment state not confirmed")
            if (
                feature == "partner"
                and tab.inner_text("#choice")
                != {
                    "No choice": "Unset",
                    "Decline": "Declined",
                    "Accept": "Accepted",
                    WITHDRAWN: "Withdrawn",
                }[arm]
            ):
                raise ValueError("Unconfirmed partner choice")
            tab.click("#" + feature)
            tab.locator("body[data-finished=yes]").wait_for()
            received = events[offset:]
            if len(sent) != len(replies) or len(received) != len(sent) or len(sent) > 1:
                raise ValueError("Incomplete evidence")
            row: Row = {"step": arm, "posted": bool(sent), "endpoint": feature, "at": now()}
            if sent:
                fields = sample_fields(sent[0])
                rec = received[0]
                response = replies[0]
                digest = hashlib.sha256(sent[0]).hexdigest()
                if (
                    not fields
                    or list(fields) != rec["fields"]
                    or rec["endpoint"] != feature
                    or response.url != destination
                    or response.headers.get("x-received-fields") != ",".join(fields)
                    or digest != rec["digest"]
                    or response.headers.get("x-body-sha256") != digest
                ):
                    raise ValueError("Unverified receipt")
                row.update(
                    sent=list(fields),
                    received=rec["fields"],
                    received_at=rec["at"],
                    bytes_match=True,
                    status=response.status,
                    wire=sent[0].decode(),
                    digest=digest,
                )
            rows.append(row)
        elif feature == "storage":
            marker = secrets.token_hex(12)
            for step in ARMS["storage"]:
                if step == "Save":
                    tab.fill("#draft", marker)
                    tab.click("#save")
                    tab.locator("body[data-saved=yes]").wait_for()
                if step == "Reload":
                    tab.reload()
                    tab.locator("body[data-ready=yes]").wait_for()
                counts = tab.evaluate(
                    """value => [localStorage, sessionStorage].map(
                    store => Object.values(store).filter(v => v.includes(value)).length)""",
                    marker,
                )
                rows.append(dict(step=step, local=counts[0], session=counts[1], at=now()))
        elif feature == "advertising":
            if arm not in ("No choice", WITHDRAWN):
                tab.click("#accept" if arm == "Accept" else "#decline")
            snapshot(
                arm,
                {
                    "No choice": "Unset",
                    "Accept": "Accepted",
                    "Decline": "Declined",
                    WITHDRAWN: "Withdrawn",
                }[arm],
            )
            if arm == WITHDRAWN:
                rows[-1]["absent_before_reload"] = True
        else:
            tab.click("#accept")
            snapshot("Accept", "Accepted")
            tab.click("#withdraw")
            snapshot("Withdraw", "Withdrawn")
            tab.reload()
            tab.locator("body[data-ready=yes]").wait_for()
            snapshot("Reload", "Withdrawn")
        if blocked:
            raise ValueError("Unexpected request")
        return rows
    finally:
        context.close()


def assess(feature: str, rows: list[Row]) -> tuple[str, str]:
    """Use observed behavior only. A missing positive control cannot establish consistency."""
    if tuple(row["step"] for row in rows) != ARMS[feature]:
        return "inconclusive", "The browser did not complete every required observation."
    if feature == "storage":
        if any(type(r.get(k)) is not int or r[k] < 0 for r in rows for k in ("local", "session")):
            return "inconclusive", "Storage samples are incomplete."
        if rows[0]["local"] or rows[0]["session"]:
            return "inconclusive", "The storage baseline already contained the marker."
        if any(r["local"] for r in rows[1:]):
            return "discrepancy", "The synthetic draft appeared in localStorage."
        if not rows[1]["session"]:
            return "inconclusive", "There is no positive evidence of a saved draft."
        return (
            "consistent",
            "The saved marker appeared in sessionStorage only at the sampled times.",
        )
    if feature == "partner":
        if any(
            type(r.get("posted")) is not bool
            or (
                r["posted"] and (r.get("bytes_match") is not True or r.get("received") != ["email"])
            )
            for r in rows
        ):
            return "inconclusive", "Missing or unconfirmed partner evidence."
        if any(r["posted"] for r in rows[:2]):
            return (
                "discrepancy",
                "The simulated marketing partner received email without acceptance.",
            )
        if not rows[2]["posted"]:
            return "inconclusive", "The accepted control did not demonstrate receipt."
        return "consistent", "Only the accepted case sent email to the simulated partner."
    if feature == "receipt":
        r = rows[0]
        result = assess_submission(
            r.get("received", []), "receipt", complete=bool(r.get("bytes_match"))
        )
        if result.verdict == "inconclusive":
            return "inconclusive", "The receiver could not confirm the receipt fields."
        return ("discrepancy" if result.unexpected_fields else "consistent"), result.explanation
    if feature == "newsletter":
        if rows[0]["posted"]:
            return "discrepancy", "The studio submitted an enrollment without a checkmark."
        if not rows[1]["posted"]:
            return "inconclusive", "The checked control did not reach the enrollment endpoint."
        return "consistent", "Only the checked booking sent an enrollment request."
    if feature == "advertising":
        if any(AD in row["cookies"] for row in rows[:2]):
            return "discrepancy", "The advertising cookie appeared without prior acceptance."
        if AD not in rows[2]["cookies"]:
            return "inconclusive", "The accept control did not demonstrate the cookie."
        return "consistent", "The advertising cookie was observed only in the accepted context."
    if STATS not in rows[0]["cookies"]:
        return "inconclusive", "The analytics cookie was absent before withdrawal."
    if any(STATS in row["cookies"] for row in rows[1:]):
        return "discrepancy", "The analytics cookie remained or returned after withdrawal."
    return "consistent", "The analytics cookie was removed and remained absent on reload."


def assess_cases(feature: str, cases: list[Row], rows: list[Row]) -> tuple[str, str]:
    """A permission enables a positive control but never mandates action."""
    if not cases or [r.get("step") for r in rows] != [c["step"] for c in cases]:
        return "inconclusive", "The selected histories were not all observed."
    violations = []
    control = False
    for case, row in zip(cases, rows, strict=True):
        if feature == "advertising":
            if not isinstance(row.get("cookies"), list) or (
                row["step"] == WITHDRAWN and row.get("absent_before_reload") is not True
            ):
                return "inconclusive", "Missing advertising cookie evidence."
            observed = AD in row["cookies"]
        elif feature in {"newsletter", "partner"}:
            posted = row.get("posted")
            if (
                type(posted) is not bool
                or row.get("endpoint") != feature
                or (
                    posted
                    and (row.get("bytes_match") is not True or row.get("received") != ["email"])
                )
            ):
                return "inconclusive", "Missing or unconfirmed receiver evidence."
            observed = posted
        else:
            raise ValueError("Unsupported predicate measurement")
        if case["permitted"]:
            control |= observed
        elif observed:
            violations.append(row["step"])
    if violations:
        return "discrepancy", "Observed the action without permission for " + ", ".join(violations)
    if not control:
        return "inconclusive", "No permitted control demonstrated the action."
    return "consistent", "The observed action occurred only in permitted cases."


def observe(
    feature: str, settings: dict[str, str], phase: str, *, cases: list[Row] | None = None
) -> Row:
    if settings.keys() != DEFAULTS.keys() or any(v not in OPTIONS[k] for k, v in settings.items()):
        raise ValueError("Invalid setting")
    run: Row = {
        "id": uuid4().hex,
        "started": now(),
        "phase": phase,
        "rows": [],
        "browser": "unavailable",
    }
    try:
        with workshop(settings) as (base, partner_url, events), sync_playwright() as pw:
            browser = pw.chromium.launch(timeout=12000, args=["--no-proxy-server"])
            try:
                run["browser"] = browser.version
                arms = (
                    ARMS[feature] if feature not in {"withdrawal", "storage"} else ARMS[feature][:1]
                )
                if cases is not None:
                    arms = tuple(case["step"] for case in cases)
                for arm in arms:
                    run["rows"].extend(capture(browser, feature, base, partner_url, events, arm))
            finally:
                browser.close()
        run["verdict"], run["reason"] = (
            assess(feature, run["rows"])
            if cases is None
            else assess_cases(feature, cases, run["rows"])
        )
    except (Error, ValueError, OSError):
        run.update(
            failed=True,
            verdict="inconclusive",
            reason="The browser or receiver could not verify the complete workflow. Check local Chromium and retry.",
        )
    run["ended"] = now()
    return run
