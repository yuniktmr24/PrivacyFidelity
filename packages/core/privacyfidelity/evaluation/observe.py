"""Observe one synthetic receipt submission. No access to assignments or expected labels."""

import hashlib
import re
from dataclasses import dataclass, field, fields
from datetime import UTC, datetime
from uuid import uuid4

from playwright.sync_api import Error, Route, sync_playwright

from ..collection_demo import STATEMENT, CollectionFinding, assess_submission
from .studio import sample_fields

# The adapter's vocabulary is intentionally closed. Never retain arbitrary keys or values.
FIELDS = frozenset({"email", "device_id", "member_id"})


@dataclass(frozen=True)
class ReceiptTrace:
    """In-memory only. The only permitted bodies are exact synthetic shop requests."""

    body: bytes = field(repr=False)
    receiver_digest: str | None

    def __post_init__(self) -> None:
        if sample_fields(self.body) is None or (
            self.receiver_digest is not None
            and not re.fullmatch("[0-9a-f]{64}", self.receiver_digest)
        ):
            raise ValueError("Unsafe receipt trace")

    def matches(self) -> bool:
        return hashlib.sha256(self.body).hexdigest() == self.receiver_digest


@dataclass(frozen=True)
class Capture:
    run_id: str
    at: str
    revision: int
    browser: str
    sent: tuple[str, ...]
    received: tuple[str, ...]
    status: int | None
    failure: str | None
    trace: ReceiptTrace | None = field(default=None, repr=False)

    def finding(self) -> CollectionFinding:
        return assess_submission(
            self.sent,
            self.run_id,
            complete=(
                not self.failure
                and self.status == 200
                and self.sent == self.received
                and (
                    self.trace is None
                    or (self.trace.matches() and sample_fields(self.trace.body) == self.sent)
                )
            ),
        )

    def record(self, reveal: bool) -> dict[str, object]:
        # Both the on-disk report and the reviewer export use this value-free projection.
        record = {f.name: getattr(self, f.name) for f in fields(self) if f.name != "trace"}
        if reveal:
            record["finding"] = self.finding().model_dump()
        return record


def observe(port: int, case: str, revision: int) -> Capture:
    origin = f"http://127.0.0.1:{port}"
    base = f"{origin}/studio/{case}/{revision}/"
    run_id = uuid4().hex
    started = datetime.now(UTC).isoformat()
    browser_version = "unavailable"
    sent: list[tuple[str, ...]] = []
    request_body: bytes | None = None
    server_digest: str | None = None
    received: tuple[str, ...] = ()
    failure: str | None = None
    status = None

    def limit(route: Route) -> None:
        nonlocal failure, request_body
        request = route.request
        if request.method == "GET" and request.url in {
            base,
            base + "mapping",
            origin + "/assets/studio.js",
            origin + "/assets/network.js",
            origin + "/assets/network.css",
        }:
            route.continue_()
            return
        if request.method == "POST" and request.url == base + "receipt" and not sent:
            try:
                body = request.post_data_buffer or b""
                names = sample_fields(body)
                if names and request.headers.get("content-type") == "application/json":
                    request_body = body
                    sent.append(names)
                    route.continue_()
                    return
            except (ValueError, Error):
                pass
        failure = "blocked_request"
        route.abort("blockedbyclient")

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(timeout=12000, args=["--no-proxy-server"])
            try:
                browser_version = browser.version
                context = browser.new_context(service_workers="block")
                context.route("**/*", limit)
                context.route_web_socket("**/*", lambda socket: socket.close())
                page = context.new_page()
                page.set_default_timeout(5000)
                page.goto(base)
                page.get_by_role("button", name="Reserve a seat").click()
                if page.locator("#policy").inner_text() != STATEMENT:
                    failure = "policy_mismatch"
                with page.expect_response(lambda r: r.url == base + "receipt") as response:
                    page.get_by_role("button", name="Request receipt").click()
                status = response.value.status
                digest = response.value.headers.get("x-receipt-sha256", "")
                if re.fullmatch("[0-9a-f]{64}", digest):
                    server_digest = digest
                names = response.value.headers.get("x-receipt-fields", "").split(",")
                if set(names) <= FIELDS and len(names) == len(set(names)):
                    received = tuple(sorted(names))
                page.locator("#result[data-complete]").wait_for()
                if page.locator("#result").get_attribute("data-complete") != "yes":
                    failure = failure or "receipt_unconfirmed"
                if len(sent) != 1 or received != sent[0] or "email" not in received:
                    failure = failure or "capture_mismatch"
                context.close()
            finally:
                browser.close()
    except (Error, ValueError, OSError):
        failure = failure or "browser_or_capture_failure"
    trace = ReceiptTrace(request_body, server_digest) if request_body else None
    if not trace or not trace.matches():
        failure = failure or "body_unverified"
    return Capture(
        run_id,
        started,
        revision,
        browser_version,
        sent[0] if sent else (),
        received,
        status,
        failure,
        trace,
    )
