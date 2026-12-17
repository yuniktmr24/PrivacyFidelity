"""Observe one synthetic receipt submission. No access to assignments or expected labels."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from uuid import uuid4

from playwright.sync_api import Error, Route, sync_playwright

from ..collection_demo import STATEMENT, CollectionFinding, assess_submission

# The adapter's vocabulary is intentionally closed. Never retain arbitrary keys or values.
FIELDS = frozenset({"email", "device_id", "member_id"})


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

    def finding(self) -> CollectionFinding:
        return assess_submission(
            self.sent,
            self.run_id,
            complete=(not self.failure and self.status == 200 and self.sent == self.received),
        )

    def record(self, reveal: bool) -> dict[str, object]:
        record = asdict(self)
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
    received: tuple[str, ...] = ()
    failure: str | None = None
    status = None

    def limit(route: Route) -> None:
        nonlocal failure
        request = route.request
        if request.method == "GET" and request.url in {
            base,
            base + "mapping",
            origin + "/assets/studio.js",
        }:
            route.continue_()
            return
        if request.method == "POST" and request.url == base + "receipt" and not sent:
            try:
                payload = request.post_data_json
                if isinstance(payload, dict) and set(payload) <= FIELDS:
                    sent.append(tuple(sorted(payload)))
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
    return Capture(
        run_id,
        started,
        revision,
        browser_version,
        sent[0] if sent else (),
        received,
        status,
        failure,
    )
