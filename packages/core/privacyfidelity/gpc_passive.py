"""Per-visit, read-only matching for an authorized, logged-out Chromium page.

Only categorical outcomes and counts cross the reporting boundary. No raw values,
URLs, field names or match tokens are retained in a report. The cookie snapshot is
taken at the end of a visit. Equality does not establish which party created a value.
"""

from __future__ import annotations

import hmac
import json
import os
import re
import secrets
from dataclasses import dataclass
from typing import Literal
from urllib.parse import parse_qsl

from playwright.sync_api import Page, Request
from publicsuffixlist import PublicSuffixList
from pydantic import BaseModel, ConfigDict, Field

from .gpc_measurement import ROLES, Role

# A narrow positive list. No authentication, account, payment or free-text fields.
COOKIES = frozenset(("_ga", "_gid", "_fbp", "_gcl_au", "pf_measure"))
FIELDS = frozenset(("cid", "client_id", "visitor_id", "analytics_id", "fbp"))
MAX_REQUESTS = 128
MAX_BYTES = 16384
MAX_VALUES = 64
_SUFFIXES = PublicSuffixList()
Decision = Literal["match_with_gpc", "no_match_with_gpc", "no_control", "inconclusive"]


def require_private_mode() -> None:
    """Reject common debugging modes that can copy raw protocol messages to disk."""
    if any(
        os.environ.get(k)
        for k in ("DEBUG", "PWDEBUG", "PLAYWRIGHT_DEBUG", "NODE_DEBUG", "SSLKEYLOGFILE")
    ):
        raise ValueError("Disable diagnostic recording before observation.")


def _site(origin: str) -> str:
    if re.fullmatch(r"http://(?:localhost|127\.0\.0\.1):[1-9]\d{0,4}", origin):
        if int(origin.rsplit(":", 1)[1]) > 65535:
            raise ValueError("Invalid local port.")
        return origin.split(":")[1]
    # Exact configured origins only. Never parse observed URLs with a caching URL parser.
    if not re.fullmatch(r"https://(?:[a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,63}", origin):
        raise ValueError("Expected a reviewed HTTPS origin or local test origin.")
    domain = _SUFFIXES.privatesuffix(origin[8:])
    if not domain:
        raise ValueError("Scope requires a registrable domain.")
    return domain


@dataclass(frozen=True, repr=False)
class Scope:
    """One approved publisher, one cross-site recipient and one analytics cookie."""

    publisher: str
    recipient: str
    cookie: str

    def __post_init__(self) -> None:
        if (
            self.cookie not in COOKIES
            or _site(self.publisher) == _site(self.recipient)
            or self.publisher.split(":")[0] != self.recipient.split(":")[0]
        ):
            raise ValueError("Unsupported passive measurement scope.")


class Counts(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)
    role: Role
    signals_verified: bool
    cookie_available: bool
    attempted: int = Field(ge=0, le=MAX_REQUESTS)
    successful: int = Field(ge=0, le=MAX_REQUESTS)
    matching_attempts: int = Field(ge=0, le=MAX_REQUESTS)
    matching_successes: int = Field(ge=0, le=MAX_REQUESTS)
    incomplete: bool

    @property
    def usable(self) -> bool:
        return (
            self.signals_verified
            and self.cookie_available
            and not self.incomplete
            and self.attempted == self.successful > 0
            and self.matching_attempts == self.matching_successes <= self.successful
        )


def compare(visits: tuple[Counts, ...]) -> Decision:
    """Compare a single predeclared scope across three fresh contexts."""
    by_role = {v.role: v for v in visits}
    if len(visits) != 3 or set(by_role) != set(ROLES) or not all(v.usable for v in visits):
        return "inconclusive"
    if not by_role["gpc_off"].matching_successes or not by_role["repeat_off"].matching_successes:
        return "no_control"
    return "match_with_gpc" if by_role["gpc_on"].matching_successes else "no_match_with_gpc"


def _candidate(value: str) -> bool:
    # Exclude short/common flags and unsupported formats. Never match substrings.
    return bool(re.fullmatch(r"[A-Za-z0-9._:-]{16,128}", value)) and len(set(value)) >= 6


def _pairs(raw: bytes) -> list[str]:
    if len(raw) > MAX_BYTES or re.search(rb"%(?![A-Fa-f0-9]{2})", raw):
        raise ValueError
    items = parse_qsl(
        raw.decode("utf-8"),
        keep_blank_values=True,
        strict_parsing=True,
        max_num_fields=MAX_VALUES,
        errors="strict",
    )
    return [v for k, v in items if k in FIELDS]


def _json_fields(raw: bytes) -> list[str]:
    values: list[str] = []

    def pairs(items: list[tuple[str, object]]) -> list[object]:
        # Inspect duplicate keys as well as objects nested inside arrays.
        for k, v in items:
            if k in FIELDS:
                if not isinstance(v, str):
                    raise ValueError
                values.append(v)
        return [v for _, v in items]

    def invalid(_: str) -> None:
        raise ValueError

    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid)
    if not isinstance(obj, list):
        raise ValueError
    stack = [(obj, 1)]
    while stack:
        node, depth = stack.pop()
        if isinstance(node, list):
            if depth > 16:
                raise ValueError
            stack.extend((child, depth + 1) for child in node)
    return values


def _fields(req: Request) -> list[str]:
    if req.method not in ("GET", "POST") or len(req.url) > MAX_BYTES:
        raise ValueError
    values = _pairs(req.url.partition("#")[0].partition("?")[2].encode())
    if req.method == "POST":
        mime = req.headers.get("content-type", "").partition(";")[0].strip().lower()
        if mime not in ("application/x-www-form-urlencoded", "application/json"):
            raise ValueError
        body = req.post_data_buffer
        if not body or len(body) > MAX_BYTES:
            raise ValueError
        values += _json_fields(body) if mime == "application/json" else _pairs(body)
    if len(values) > MAX_VALUES:
        raise ValueError
    return values


class PassiveVisit:
    """Attach before navigation, call finish after the window, discard on exit.

    Use one instance per fresh context. Listeners only observe existing events and
    make no requests. Never attach tracing, HAR, persistent profiles or debug logs.
    """

    def __init__(self, page: Page, scope: Scope, role: Role):
        require_private_mode()
        if role not in ROLES:
            raise ValueError("Unknown visit role.")
        self._page: Page | None = page
        self._scope = scope
        self._role = role
        self._key = secrets.token_bytes(32)
        self._pending: dict[int, set[bytes]] = {}
        self._finished: list[tuple[set[bytes], bool]] = []
        self._incomplete = False
        self._documents = 0
        self._document_ok = False
        self._headers = True
        self._active = False

    def __enter__(self) -> PassiveVisit:
        if self._active or not self._key or self._page is None:
            raise ValueError("One observation per visit.")
        self._active = True
        try:
            self._page.on("request", self._request)
            self._page.on("requestfinished", self._done)
            self._page.on("requestfailed", self._failed)
        except Exception:
            self.close()
            raise ValueError("Passive observation unavailable.") from None
        return self

    def close(self) -> None:
        self._pending.clear()
        self._finished.clear()
        self._key = b""
        page, self._page = self._page, None
        if not self._active or page is None:
            return
        self._active = False
        for event, handler in (
            ("request", self._request),
            ("requestfinished", self._done),
            ("requestfailed", self._failed),
        ):
            try:
                page.remove_listener(event, handler)
            except Exception:
                self._incomplete = True

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _digest(self, value: str) -> bytes:
        return hmac.digest(self._key, value.encode("ascii"), "sha256")

    def _header_ok(self, req: Request) -> bool:
        return req.headers.get("sec-gpc") == ("1" if self._role == "gpc_on" else None)

    def _request(self, req: Request) -> None:
        if not self._active or self._page is None:
            return
        try:
            if req.is_navigation_request() and req.frame == self._page.main_frame:
                self._documents += 1
                self._headers &= self._header_ok(req)
                if req.url != self._scope.publisher + "/" or req.method != "GET":
                    self._incomplete = True
            if req.method == "OPTIONS" or not req.url.startswith(self._scope.recipient + "/"):
                return
            if len(self._pending) + len(self._finished) >= MAX_REQUESTS or id(req) in self._pending:
                self._incomplete = True
                return
            self._pending[id(req)] = set()
            self._headers &= self._header_ok(req)
            self._pending[id(req)] = {self._digest(v) for v in _fields(req) if _candidate(v)}
        except Exception:
            # No parser errors, payloads or Playwright diagnostics in logs or results.
            self._incomplete = True

    def _done(self, req: Request) -> None:
        if not self._active or self._page is None:
            return
        try:
            if id(req) in self._pending or (
                req.is_navigation_request() and req.frame == self._page.main_frame
            ):
                response = req.response()
                ok = response is not None and 200 <= response.status < 300
                if not ok:
                    self._incomplete = True
                if id(req) in self._pending:
                    self._finished.append((self._pending.pop(id(req)), ok))
                else:
                    self._document_ok = ok
        except Exception:
            self._incomplete = True

    def _failed(self, req: Request) -> None:
        if self._active and id(req) in self._pending:
            self._finished.append((self._pending.pop(id(req)), False))
            self._incomplete = True

    def finish(self) -> Counts:
        if not self._active or self._page is None:
            raise ValueError("No active visit.")
        signal = False
        source = None
        try:
            try:
                if self._page.url != self._scope.publisher + "/":
                    raise ValueError
                state = self._page.evaluate("""() => {
                    const v = navigator.globalPrivacyControl;
                    return v === true ? true : v === false || v === undefined ? false : null;
                }""")
                signal = state is (self._role == "gpc_on")
                for cookie in self._page.context.cookies([self._scope.publisher + "/"]):
                    if cookie["name"] != self._scope.cookie or cookie["httpOnly"]:
                        continue
                    if source is not None or not _candidate(cookie["value"]):
                        self._incomplete = True
                        break
                    source = self._digest(cookie["value"])
                if self._page.url != self._scope.publisher + "/":
                    self._incomplete = True
            except Exception:
                self._incomplete = True
            requests = self._finished + [(values, False) for values in self._pending.values()]
            return Counts(
                role=self._role,
                signals_verified=signal and self._documents == 1 and self._headers,
                cookie_available=source is not None,
                attempted=len(requests),
                successful=sum(ok for _, ok in requests),
                matching_attempts=sum(source in values for values, _ in requests),
                matching_successes=sum(ok and source in values for values, ok in requests),
                incomplete=self._incomplete or bool(self._pending) or not self._document_ok,
            )
        finally:
            self.close()
