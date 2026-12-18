"""Observe one synthetic receipt submission. No access to assignments or expected labels."""

import hashlib
import re
from dataclasses import dataclass, field, fields
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from playwright.sync_api import Error, Route, sync_playwright

from ..collection_demo import STATEMENT, CollectionFinding, assess_submission
from .studio import sample_fields

# The adapter's vocabulary is intentionally closed. Never retain arbitrary keys or values.
FIELDS = frozenset({"email", "device_id", "member_id"})


def transaction_status(status: int | None) -> Literal["succeeded", "failed", "unconfirmed"]:
    """HTTP outcome of the local POST. Never implies an email was delivered."""
    if status is not None and 200 <= status < 300:
        return "succeeded"
    if status is not None and 400 <= status < 600:
        return "failed"
    return "unconfirmed"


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
    legacy_fields_only: bool = False

    @property
    def receipt_verified(self) -> bool:
        """Verify which fields reached the receiver independently of the HTTP outcome."""
        if (
            self.sent != self.received
            or "email" not in self.received
            or len(set(self.received)) != len(self.received)
            or not set(self.received) <= FIELDS
        ):
            return False
        if self.trace is None:
            # Only historical field-name captures from before the viewer used this protocol.
            return self.legacy_fields_only and self.failure in (None, "receipt_unconfirmed")
        return self.trace.matches() and sample_fields(self.trace.body) == self.received

    def finding(self) -> CollectionFinding:
        if not self.receipt_verified:
            return CollectionFinding(
                verdict="inconclusive",
                unexpected_fields=[],
                evidence_ids=[],
                explanation="The fields received by the server could not be verified.",
            )
        return assess_submission(self.received, self.run_id, complete=True)

    def record(self, reveal: bool) -> dict[str, object]:
        # Both the on-disk report and the reviewer export use this value-free projection.
        record = {f.name: getattr(self, f.name) for f in fields(self) if f.name != "trace"}
        record["receipt_verified"] = self.receipt_verified
        record["transaction_status"] = transaction_status(self.status)
        if reveal:
            record["finding"] = self.finding().model_dump()
        return record


def observe(
    port: int, case: str, revision: int, prefix: str = "", *, expected_statement: str = STATEMENT
) -> Capture:
    root = f"http://127.0.0.1:{port}{prefix}"
    base = f"{root}/studio/{case}/{revision}/"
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
            root + "/assets/studio.js",
            root + "/assets/network.js",
            root + "/assets/network.css",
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
                if page.locator("#policy").inner_text() != expected_statement:
                    raise ValueError("Unexpected checkout policy")
                with page.expect_response(lambda r: r.url == base + "receipt") as response:
                    page.get_by_role("button", name="Request receipt").click()
                status = response.value.status
                digest = response.value.headers.get("x-receipt-sha256", "")
                if re.fullmatch("[0-9a-f]{64}", digest):
                    server_digest = digest
                names = response.value.headers.get("x-receipt-fields", "").split(",")
                if set(names) <= FIELDS and len(names) == len(set(names)):
                    received = tuple(sorted(names))
                if len(sent) != 1 or received != sent[0] or "email" not in received:
                    failure = failure or (
                        "receiver_evidence_missing" if not received else "capture_mismatch"
                    )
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
