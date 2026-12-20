"""Memory-only requests and canaries. No website loads, persisted fixtures or identifiers."""

import hashlib
import json
import secrets
from types import SimpleNamespace

import pytest
from privacyfidelity.gpc_passive import MAX_REQUESTS, Counts, PassiveVisit, Scope, compare
from privacyfidelity.gpc_passive_demo import main

PUB = "https://www.store.example.com"
DEST = "https://ads.example.org"
SCOPE = Scope(PUB, DEST, "_ga")


class Page:
    def __init__(self, value, on=False):
        self.url = PUB + "/"
        self.main_frame = object()
        self.listeners = {}
        self.on_state = on
        self.values = [dict(name="_ga", httpOnly=False, value=value)]
        self.context = SimpleNamespace(cookies=lambda _: self.values)

    def on(self, event, callback):
        self.listeners[event] = callback

    def remove_listener(self, event, callback):
        assert self.listeners.pop(event) == callback

    def evaluate(self, _):
        return self.on_state

    def start(self, url=None, body=None, mime="application/json", status=200, signal=False):
        headers = {"content-type": mime}
        if signal:
            headers["sec-gpc"] = "1"
        req = SimpleNamespace(
            url=url or self.url,
            headers=headers,
            frame=self.main_frame,
            is_navigation_request=lambda: url is None,
            method="GET" if body is None else "POST",
            post_data_buffer=body,
            response=lambda: SimpleNamespace(status=status),
        )
        self.listeners["request"](req)
        return req

    def complete(self, *args, **kw):
        self.listeners["requestfinished"](self.start(*args, **kw))


def test_all_channels_exact_values_only_and_cleanup(capsys, caplog):
    canary = secrets.token_hex(24)
    page = Page(canary)
    with PassiveVisit(page, SCOPE, "gpc_off") as obs:
        page.complete()
        page.complete(DEST + "/pixel?cid=no&cid=" + canary + "&visitor_id=" + canary)
        page.complete(
            DEST + "/",
            ("foo=1&client_id=%" + format(ord(canary[0]), "x") + canary[1:]).encode(),
            "application/x-www-form-urlencoded; charset=UTF-8",
        )
        page.complete(
            DEST + "/", ('{"events":[{"visitor_id":"' + canary + '","visitor_id":"not"}]}').encode()
        )
        page.complete(DEST + "/?cid=" + canary + "-longer&unknown=" + canary)
        page.complete(DEST + "/", json.dumps({"other": canary}).encode())
        page.complete(DEST + "/" + canary)
        page.complete(DEST + ".example.com/?cid=" + canary)
        page.complete(DEST + "@other.example.org/?cid=" + canary)
        page.complete(PUB + "/?cid=" + canary)
        assert all(isinstance(x, bytes) and len(x) == 32 for vals, _ in obs._finished for x in vals)
        first = obs._digest(canary)
        report = obs.finish()
    assert not page.listeners and not obs._key and not obs._finished and not obs._pending
    assert obs._page is None
    assert report.usable and report.attempted == 6 and report.matching_successes == 3
    with PassiveVisit(page, SCOPE, "gpc_off") as again:
        assert first != again._digest(canary)
    with pytest.raises(ValueError):
        obs.finish()
    data = report.model_dump_json() + repr(vars(obs)) + caplog.text + "".join(capsys.readouterr())
    for value in [canary, first.hex(), hashlib.sha256(canary.encode()).hexdigest()]:
        assert value not in data
    assert all(v not in report.model_dump_json() for v in (DEST, PUB, "_ga", "cid", "visitor_id"))


@pytest.mark.parametrize(
    "other,name",
    [
        (PUB, "_ga"),
        ("https://another.example.com", "_ga"),
        ("http://example.org", "_ga"),
        (DEST + "/", "_ga"),
        (DEST + "?foo", "_ga"),
        (DEST, "session"),
        (DEST, "access_token"),
        (DEST, "password"),
        ("https://x@ads.example.org", "_ga"),
        ("https://com", "_ga"),
    ],
)
def test_scope_rejects_unsafe_sources_and_destinations(other, name):
    with pytest.raises(ValueError):
        Scope(PUB, other, name)


@pytest.mark.parametrize(
    "body,mime",
    [
        (b"{", "application/json"),
        (b"{}" * 8500, "application/json"),
        (b"[NaN]", "application/json"),
        (b'{"client_id":{"other":"text"}}', "application/json"),
        (b"[" * 20 + b"]" * 20, "application/json"),
        (b"\xff", "application/json"),
        (b"file", "multipart/form-data"),
        (b"arbitrary", "text/plain"),
        (b"cid=%ZZ", "application/x-www-form-urlencoded"),
        (b"cid=1&" * 90, "application/x-www-form-urlencoded"),
    ],
)
def test_unsupported_data_cannot_establish_absence(body, mime):
    page = Page(secrets.token_hex(16))
    with PassiveVisit(page, SCOPE, "gpc_off") as obs:
        page.complete()
        page.complete(DEST + "/", body, mime)
        result = obs.finish()
    assert result.incomplete and not result.usable


@pytest.mark.parametrize(
    "problem",
    [
        "missing",
        "http_only",
        "short",
        "ambiguous",
        "wrong_cookie",
        "missing_header",
        "js_only",
        "failed",
        "pending",
        "http_error",
        "missing_document",
        "navigated",
        "capture",
        "over_limit",
    ],
)
def test_exclusions_and_transport_status(problem, capsys, caplog):
    marker = secrets.token_hex(16)
    page = Page(marker, True)
    with PassiveVisit(page, SCOPE, "gpc_on") as obs:
        if problem != "missing_document":
            page.complete(signal=problem != "js_only")
        if problem == "missing":
            page.values.clear()
        if problem == "http_only":
            page.values[0]["httpOnly"] = True
        if problem == "short":
            page.values[0]["value"] = "short"
        if problem == "ambiguous":
            page.values *= 2
        if problem == "wrong_cookie":
            page.values[0]["name"] = "session"
        if problem == "navigated":
            page.url = PUB + "/changed"
        if problem == "capture":

            def fail(_):
                raise RuntimeError(marker)

            page.context.cookies = fail
        url = DEST + "/?client_id=" + marker
        req = page.start(
            url, status=503 if problem == "http_error" else 200, signal=problem != "missing_header"
        )
        if problem == "failed":
            page.listeners["requestfailed"](req)
        elif problem != "pending":
            page.listeners["requestfinished"](req)
        if problem == "over_limit":
            for _ in range(MAX_REQUESTS):
                page.complete(url, signal=True)
        result = obs.finish()
    assert not result.usable and not page.listeners
    if problem in ("failed", "pending", "http_error"):
        assert result.matching_attempts == 1 and not result.matching_successes
    assert marker not in result.model_dump_json() + caplog.text + "".join(capsys.readouterr())


def test_closed_on_exception_and_no_diagnostic_recording(monkeypatch):
    page = Page(secrets.token_hex(16))
    with pytest.raises(RuntimeError), PassiveVisit(page, SCOPE, "gpc_off") as obs:
        page.complete()
        raise RuntimeError
    assert not page.listeners and not obs._key and obs._page is None
    monkeypatch.setenv("DEBUG", "pw:protocol")
    with pytest.raises(ValueError):
        PassiveVisit(page, SCOPE, "gpc_off")


def test_triplet_integrity_and_report_boundary():
    def arm(role, found):
        return Counts(
            role=role,
            signals_verified=True,
            cookie_available=True,
            attempted=1,
            successful=1,
            matching_attempts=found,
            matching_successes=found,
            incomplete=False,
        )

    a, b, c = arm("gpc_off", 1), arm("repeat_off", 1), arm("gpc_on", 0)
    assert compare((c, a, b)) == "no_match_with_gpc"
    assert compare((a, b, arm("gpc_on", 1))) == "match_with_gpc"
    assert compare((a, arm("repeat_off", 0), c)) == "no_control"
    assert compare((a, b)) == compare((a, a, c)) == "inconclusive"
    assert compare((a, b, c.model_copy(update={"matching_successes": 1}))) == "inconclusive"
    marker = secrets.token_hex(16)
    with pytest.raises(ValueError) as exc:
        Counts.model_validate({**a.model_dump(), "url": marker})
    assert marker not in str(exc.value)


def test_no_target_argument_or_raw_exception(monkeypatch, capsys):
    marker = secrets.token_hex(16)
    monkeypatch.setattr("sys.argv", ["probe", "--url", marker])
    assert main() == 2

    def fail():
        raise RuntimeError(marker)

    monkeypatch.setattr("sys.argv", ["probe"])
    monkeypatch.setattr("privacyfidelity.gpc_passive_demo.run", fail)
    assert main() == 2
    assert marker not in "".join(capsys.readouterr())
