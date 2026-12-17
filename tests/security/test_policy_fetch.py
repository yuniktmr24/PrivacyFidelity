"""Deterministic retrieval security checks; no external requests."""
from __future__ import annotations

import socket
import time
from typing import Any

import pytest
from privacyfidelity import policy_fetch as fetch
from privacyfidelity.contracts import digest


@pytest.mark.parametrize("url", [
    "file:///etc/passwd", "ftp://example.org/", "https://u:p@example.org/",
    "https://example.org:8080/", "https://example.org/?token=secret",
    "https://example.org/\r\nX-Evil:yes", "https://example.org\\@127.0.0.1/",
    "https://[fe80::1%25eth0]/", "https://example.org:invalid/", "https://",
])
def test_reject_malformed_url(url: str) -> None:
    with pytest.raises(fetch.PolicyFetchError):
        fetch.validate_url(url)


def test_fragment_stripped_and_unicode_path_encoded() -> None:
    assert fetch.validate_url("https://EXAMPLE.org/café#policy") == "https://example.org/caf%C3%A9"


@pytest.mark.parametrize("address", [
    "127.0.0.1", "10.0.0.1", "169.254.169.254", "192.168.1.1", "100.64.0.1",
    "::1", "fc00::1", "fe80::1", "::ffff:127.0.0.1", "224.0.0.1", "ff02::1",
    "192.0.2.1", "2001:db8::1", "0.0.0.0",
])
def test_reject_nonpublic_addresses(address: str) -> None:
    assert not fetch.public_ip(address)


def test_reject_entire_mixed_dns_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
    ])
    with pytest.raises(fetch.PolicyFetchError, match="publicly routable"):
        fetch.resolve_public("example.org", 443, time.monotonic() + 1)


def html(body: str, **headers: str) -> fetch._Response:
    return fetch._Response(200, {"content-type": "text/html", **headers}, body.encode())


def install_pages(monkeypatch: pytest.MonkeyPatch, pages: dict[str, fetch._Response]) -> list[str]:
    calls: list[str] = []

    def request(url: str, deadline: float) -> fetch._Response:
        calls.append(url)
        assert deadline > time.monotonic()
        return pages[url]

    monkeypatch.setattr(fetch, "_request", request)
    return calls


def test_discovery_exact_snapshot_no_remote_canonical(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = install_pages(monkeypatch, {
        "https://example.org/": html('<a href="https://other.org/privacy">Privacy</a>'
                                      '<a href="/privacy">Privacy</a>'),
        "https://example.org/privacy": html('<html lang="en"><title>Privacy policy</title>'
            '<link rel="canonical" href="https://evil.org"><script>leak()</script>'
            '<style>secret</style><p>We <strong>never</strong> sell data.</p>'
            '<p>We retain it for 30 days.</p></html>'),
    })
    result = fetch.fetch_policy("https://example.org/#top")
    assert calls == ["https://example.org/", "https://example.org/privacy"]
    assert result.final_url == "https://example.org/privacy"
    assert result.normalized_text == "We never sell data.\n\nWe retain it for 30 days."
    assert result.sha256 == digest(result.normalized_text)
    assert result.fetched_at.tzinfo is not None
    assert result.locale == "en"


def test_direct_override_skips_discovery(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = install_pages(monkeypatch, {"https://example.org/notice": html(
        '<p>We collect data.</p><a href="/privacy">Privacy</a>')})
    assert fetch.fetch_policy("https://example.org/notice", True).normalized_text
    assert len(calls) == 1


@pytest.mark.parametrize("response, message", [
    (html("<p>hello</p>"), "No same-host"),
    (html('<html lang="fr"><p>Bonjour</p></html>'), "English"),
    (html("<p>hello</p>", **{"content-language": "de"}), "English"),
    (fetch._Response(200, {"content-type": "application/pdf"}, b"%PDF"), "Only HTML"),
    (fetch._Response(403, {}, b"SECRET"), "blocked"),
    (html("<script>only javascript</script><title>Privacy</title>"), "empty"),
])
def test_graceful_failures(
    monkeypatch: pytest.MonkeyPatch, response: fetch._Response, message: str
) -> None:
    install_pages(monkeypatch, {"https://example.org/": response})
    with pytest.raises(fetch.PolicyFetchError, match=message) as error:
        fetch.fetch_policy("https://example.org/")
    assert "SECRET" not in str(error.value)


@pytest.mark.parametrize("location", ["http://example.org/", "https://example.org/?secret=x",
                                        "https://example.org/\r\nInjected:yes"])
def test_invalid_redirect(monkeypatch: pytest.MonkeyPatch, location: str) -> None:
    install_pages(monkeypatch, {"https://example.org/": fetch._Response(
        302, {"location": location}, b"")})
    with pytest.raises(fetch.PolicyFetchError):
        fetch.fetch_policy("https://example.org/", True)


def test_redirect_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = install_pages(monkeypatch, {"https://example.org/": fetch._Response(
        302, {"location": "/"}, b"")})
    with pytest.raises(fetch.PolicyFetchError, match="too many"):
        fetch.fetch_policy("https://example.org/", True)
    assert len(calls) == 4


def test_redirect_to_private_revalidated(monkeypatch: pytest.MonkeyPatch) -> None:
    real_request = fetch._request

    def request(url: str, deadline: float) -> fetch._Response:
        if url == "https://example.org/":
            return fetch._Response(302, {"location": "https://127.0.0.1/"}, b"")
        return real_request(url, deadline)

    monkeypatch.setattr(fetch, "_request", request)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))])
    with pytest.raises(fetch.PolicyFetchError, match="publicly routable"):
        fetch.fetch_policy("https://example.org/", True)


def test_pinned_connection_does_not_resolve_again(monkeypatch: pytest.MonkeyPatch) -> None:
    connected: list[tuple[str, int]] = []

    class FakeSocket:
        def settimeout(self, timeout: float) -> None:
            assert timeout > 0

        def connect(self, address: tuple[str, int]) -> None:
            connected.append(address)

    monkeypatch.setattr(socket, "socket", lambda *a: FakeSocket())
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: pytest.fail("DNS rebinding"))
    conn = fetch._PinnedConnection("example.org", 80, (socket.AF_INET, "8.8.8.8"),
                                   False, time.monotonic() + 1)
    conn.connect()
    assert connected == [("8.8.8.8", 80)]


@pytest.mark.parametrize("headers, body", [
    ({"content-length": str(fetch.MAX_BYTES + 1)}, b""),
    ({"content-encoding": "gzip"}, b""),
    ({}, b"x" * (fetch.MAX_BYTES + 1)),
    ({"content-length": "10"}, b"short"),
])
def test_transport_body_limits(
    monkeypatch: pytest.MonkeyPatch, headers: dict[str, str], body: bytes
) -> None:
    class FakeResponse:
        status = 200
        offset = 0

        def close(self) -> None:
            pass

        def getheaders(self) -> list[tuple[str, str]]:
            return list(headers.items())

        def read1(self, size: int) -> bytes:
            chunk = body[self.offset:self.offset + size]
            self.offset += len(chunk)
            return chunk

    class FakeConnection:
        wire_socket = None

        def __init__(self, *args: Any) -> None:
            pass

        def request(self, *args: Any, **kwargs: Any) -> None:
            assert args[0] == "GET"
            assert kwargs["headers"]["Accept-Encoding"] == "identity"

        def getresponse(self) -> FakeResponse:
            return FakeResponse()

        def close(self) -> None:
            pass

    monkeypatch.setattr(fetch, "resolve_public", lambda *a: [(socket.AF_INET, "8.8.8.8")])
    monkeypatch.setattr(fetch, "_PinnedConnection", FakeConnection)
    with pytest.raises(fetch.PolicyFetchError):
        fetch._request("https://example.org/", time.monotonic() + 1)


def test_tls_keeps_original_sni(monkeypatch: pytest.MonkeyPatch) -> None:
    names: list[str] = []
    calls: list[str] = []

    class FakeSocket:
        def settimeout(self, timeout: float) -> None:
            pass

        def connect(self, address: tuple[str, int]) -> None:
            assert address == ("8.8.8.8", 443)

        def do_handshake(self) -> None:
            calls.append("handshake")

    class FakeContext:
        def wrap_socket(self, sock: FakeSocket, *, server_hostname: str,
                        do_handshake_on_connect: bool) -> FakeSocket:
            names.append(server_hostname)
            assert not do_handshake_on_connect
            return sock

    monkeypatch.setattr(socket, "socket", lambda *a: FakeSocket())
    monkeypatch.setattr(fetch.ssl, "create_default_context", lambda: FakeContext())
    conn = fetch._PinnedConnection("example.org", 443, (socket.AF_INET, "8.8.8.8"),
                                   True, time.monotonic() + 1)
    conn.connect()
    assert names == ["example.org"]
    assert calls == ["handshake"]


def test_dns_wait_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    def slow_dns(*args: Any, **kwargs: Any) -> list[Any]:
        time.sleep(0.05)
        return []

    monkeypatch.setattr(socket, "getaddrinfo", slow_dns)
    with pytest.raises(fetch.PolicyFetchError, match="timed out"):
        fetch.resolve_public("example.org", 443, time.monotonic() + 0.005)


def test_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(fetch.PolicyFetchError, match="timed out"):
        fetch._remaining(time.monotonic() - 1)


def test_discovery_cannot_downgrade(monkeypatch: pytest.MonkeyPatch) -> None:
    install_pages(monkeypatch, {"https://example.org/": html(
        '<a href="http://example.org/privacy">Privacy</a>')})
    with pytest.raises(fetch.PolicyFetchError, match="No same-host"):
        fetch.fetch_policy("https://example.org/")


@pytest.mark.parametrize("address", [
    "2002:7f00:1::", "2002:0808:0808::", "64:ff9b::7f00:1",
    "64:ff9b:1::a00:1", "2001:0000:4136:e378:8000:63bf:3fff:fdd2",
])
def test_transition_ipv6_fails_closed(address: str) -> None:
    assert not fetch.public_ip(address)


@pytest.mark.parametrize("address", ["8.8.8.8", "2606:4700:4700::1111", "::ffff:8.8.8.8"])
def test_public_addresses(address: str) -> None:
    assert fetch.public_ip(address)
