"""Bounded public HTML retrieval without browser execution or subresources."""
from __future__ import annotations

import http.client
import ipaddress
import re
import socket
import ssl
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

from .contracts import digest
from .policy_contracts import PolicySnapshot

MAX_BYTES = 1_048_576
TOTAL_SECONDS = 20.0
_DNS_SLOTS = threading.BoundedSemaphore(2)
_TRANSITION_NETWORKS = tuple(ipaddress.IPv6Network(prefix) for prefix in (
    "64:ff9b::/96", "64:ff9b:1::/48", "2002::/16", "2001::/32",
))


class PolicyFetchError(ValueError):
    """Safe user-facing failure, excluding remote response bodies."""


def validate_url(url: str) -> str:
    if len(url) > 2048 or re.search(r"[\x00-\x20\x7f\\]", url):
        raise PolicyFetchError("Use an HTTP(S) URL without spaces or control characters.")
    try:
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port
        if parts.scheme not in {"http", "https"} or not host:
            raise ValueError
        if parts.username is not None or parts.password is not None or parts.query:
            raise ValueError
        if port is not None and port not in {80, 443}:
            raise ValueError
        host = host.encode("idna").decode("ascii").lower()
        if "%" in host or not re.fullmatch(r"[a-z0-9.:-]+", host):
            raise ValueError
        authority = (f"[{host}]" if ":" in host else host) + (f":{port}" if port else "")
        path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
        return urlunsplit((parts.scheme, authority, path, "", ""))
    except (ValueError, UnicodeError) as exc:
        raise PolicyFetchError(
            "Use HTTP(S) on port 80 or 443, without credentials or query parameters."
        ) from exc


def public_ip(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
        if isinstance(address, ipaddress.IPv6Address):
            # Translation/tunneling may route embedded addresses outside global-IP checks.
            if any(address in network for network in _TRANSITION_NETWORKS):
                return False
            if address.ipv4_mapped:
                address = address.ipv4_mapped
        return address.is_global and not (
            address.is_multicast or address.is_reserved or address.is_unspecified
        )
    except ValueError:
        return False


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise PolicyFetchError("Policy retrieval timed out. Try pasting the policy text.")
    return remaining


def resolve_public(host: str, port: int, deadline: float) -> list[tuple[int, str]]:
    """Bound resolver wait and outstanding daemon lookups, including stuck OS calls."""
    if not _DNS_SLOTS.acquire(blocking=False):
        raise PolicyFetchError("DNS lookup capacity is busy. Try again or paste the policy text.")
    done = threading.Event()
    addresses: list[tuple[int, str]] = []
    failed: list[bool] = []

    def resolve() -> None:
        try:
            for family, _, _, _, sockaddr in socket.getaddrinfo(
                host, port, type=socket.SOCK_STREAM
            ):
                addresses.append((family, str(sockaddr[0])))
        except OSError:
            failed.append(True)
        finally:
            _DNS_SLOTS.release()
            done.set()

    threading.Thread(target=resolve, daemon=True, name="policy-dns").start()
    if not done.wait(min(5.0, _remaining(deadline))):
        raise PolicyFetchError("DNS lookup timed out. Try pasting the policy text.")
    if failed or not addresses:
        raise PolicyFetchError("The website hostname could not be resolved.")
    if any(not public_ip(address) for _, address in addresses):
        raise PolicyFetchError("Only publicly routable website addresses are allowed.")
    return list(dict.fromkeys(addresses))


class _PinnedConnection(http.client.HTTPConnection):
    def __init__(
        self, host: str, port: int, address: tuple[int, str], tls: bool, deadline: float
    ) -> None:
        super().__init__(host, port, timeout=_remaining(deadline))
        self.address, self.tls, self.deadline = address, tls, deadline
        self.wire_socket: socket.socket | None = None

    def close(self) -> None:
        # getresponse() closes the connection when the peer sends Connection: close.
        # Keep the transport alive while its response file is being read so TLS
        # timeout updates and the deadline watchdog still address a live socket.
        # This single-use connection's owner closes wire_socket in _request.finally.
        self.sock = None
        super().close()

    def connect(self) -> None:
        family, ip = self.address
        sock = socket.socket(family, socket.SOCK_STREAM)
        self.sock = sock
        self.wire_socket = sock
        sock.settimeout(_remaining(self.deadline))
        sock.connect((ip, self.port))
        if self.tls:
            context = ssl.create_default_context()
            wrapped = context.wrap_socket(
                sock, server_hostname=self.host, do_handshake_on_connect=False
            )
            self.sock = wrapped
            self.wire_socket = wrapped
            wrapped.settimeout(_remaining(self.deadline))
            wrapped.do_handshake()


@dataclass(frozen=True)
class _Response:
    status: int
    headers: dict[str, str]
    body: bytes


def _request(url: str, deadline: float) -> _Response:
    parts = urlsplit(url)
    host = parts.hostname
    assert host is not None
    port = parts.port or (443 if parts.scheme == "https" else 80)
    addresses = resolve_public(host, port, deadline)
    connection = _PinnedConnection(host, port, addresses[0], parts.scheme == "https", deadline)

    def abort() -> None:
        sock = connection.wire_socket
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()

    timer = threading.Timer(_remaining(deadline), abort)
    timer.daemon = True
    timer.start()
    response: http.client.HTTPResponse | None = None
    try:
        connection.request("GET", parts.path or "/", headers={
            "Host": parts.netloc, "Accept": "text/html, application/xhtml+xml",
            "Accept-Encoding": "identity", "Connection": "close",
            "User-Agent": "PrivacyFidelity/0.3 policy-retrieval",
        })
        response = connection.getresponse()
        headers = {key.lower(): value for key, value in response.getheaders()}
        if response.status != 200:
            return _Response(response.status, headers, b"")
        if headers.get("content-encoding", "identity").lower() not in {"", "identity"}:
            raise PolicyFetchError("Compressed responses are unsupported. Paste the policy text.")
        length = headers.get("content-length")
        if length is not None and (not length.isdecimal() or int(length) > MAX_BYTES):
            raise PolicyFetchError("The policy response exceeds the supported size limit.")
        chunks: list[bytes] = []
        total = 0
        while True:
            if connection.wire_socket is not None:
                connection.wire_socket.settimeout(_remaining(deadline))
            else:
                _remaining(deadline)
            chunk = response.read1(min(65536, MAX_BYTES + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > MAX_BYTES:
                raise PolicyFetchError("The policy response exceeds the supported size limit.")
        if length is not None and total != int(length):
            raise PolicyFetchError("The website returned an incomplete policy response.")
        return _Response(response.status, headers, b"".join(chunks))
    except (OSError, http.client.HTTPException, ValueError) as exc:
        if isinstance(exc, PolicyFetchError):
            raise
        raise PolicyFetchError(
            "The website could not be retrieved securely. Paste the policy text."
        ) from exc
    finally:
        timer.cancel()
        if response is not None:
            response.close()
        connection.close()
        if connection.wire_socket is not None:
            connection.wire_socket.close()


class _HTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text: list[str] = []
        self.title: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.language = ""
        self.suppressed: list[str] = []
        self.in_title = False
        self.link: str | None = None
        self.link_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "html":
            self.language = attributes.get("lang") or ""
        if tag in {"script", "style", "template", "noscript"}:
            self.suppressed.append(tag)
        if self.suppressed:
            return
        if tag == "title":
            self.in_title = True
        if tag == "a":
            self.link, self.link_text = attributes.get("href"), []
        if tag in {"p", "div", "br", "li", "h1", "h2", "h3", "section", "article"}:
            self.text.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if self.suppressed:
            if tag == self.suppressed[-1]:
                self.suppressed.pop()
            return
        if tag == "title":
            self.in_title = False
        if tag == "a" and self.link is not None:
            self.links.append((self.link, " ".join(self.link_text)))
            self.link = None
        if tag in {"p", "div", "li", "h1", "h2", "h3", "section", "article"}:
            self.text.append("\n")

    def handle_data(self, data: str) -> None:
        if self.suppressed:
            return
        if self.in_title:
            self.title.append(data)
        else:
            self.text.append(data)
        if self.link is not None:
            self.link_text.append(data)


def _html(response: _Response) -> _HTML:
    content_type = response.headers.get("content-type", "").lower()
    if content_type.split(";", 1)[0].strip() not in {"text/html", "application/xhtml+xml"}:
        raise PolicyFetchError("Only HTML policies are supported; paste text for PDFs or other formats.")
    language = response.headers.get("content-language", "").lower().strip()
    if language and not re.fullmatch(r"en(?:-[a-z0-9]+)*", language):
        raise PolicyFetchError("This milestone supports English policy text only.")
    charset = re.search(r"charset\s*=\s*[\"']?([^\s;\"']+)", content_type)
    encoding = charset.group(1) if charset else "utf-8"
    if encoding not in {"utf-8", "utf8", "us-ascii", "iso-8859-1", "windows-1252"}:
        raise PolicyFetchError("The policy text encoding is unsupported; paste the text instead.")
    try:
        source = response.body.decode(encoding, errors="strict")
    except UnicodeError as exc:
        raise PolicyFetchError("The policy text could not be decoded; paste the text instead.") from exc
    parsed = _HTML()
    parsed.feed(source)
    if parsed.language and not re.fullmatch(r"en(?:-[a-z0-9]+)*", parsed.language.lower()):
        raise PolicyFetchError("This milestone supports English policy text only.")
    return parsed


def _retrieve(url: str, deadline: float) -> tuple[str, _HTML]:
    for redirects in range(4):
        response = _request(url, deadline)
        if response.status in {301, 302, 303, 307, 308}:
            if redirects == 3 or not response.headers.get("location"):
                raise PolicyFetchError("The website redirected too many times or omitted its destination.")
            location = response.headers["location"]
            if re.search(r"[\x00-\x20\x7f\\]", location):
                raise PolicyFetchError("The website returned an invalid redirect destination.")
            destination = validate_url(urljoin(url, location))
            if urlsplit(url).scheme == "https" and urlsplit(destination).scheme != "https":
                raise PolicyFetchError("An insecure redirect was refused.")
            url = destination
            continue
        if response.status != 200:
            raise PolicyFetchError("The website blocked retrieval or returned an error. Paste the policy text.")
        return url, _html(response)
    raise AssertionError("unreachable")


def fetch_policy(url: str, direct_policy: bool = False) -> PolicySnapshot:
    """Fetch a policy or discover one same-host link within one shared time budget."""
    original = validate_url(url)
    deadline = time.monotonic() + TOTAL_SECONDS
    final_url, parsed = _retrieve(original, deadline)
    if not direct_policy:
        policy_link: str | None = None
        for href, label in parsed.links:
            if not re.search(r"privacy", href + " " + label, re.I):
                continue
            try:
                candidate = validate_url(urljoin(final_url, href))
            except PolicyFetchError:
                continue
            if urlsplit(final_url).scheme == "https" and urlsplit(candidate).scheme != "https":
                continue
            if urlsplit(candidate).hostname == urlsplit(final_url).hostname and candidate != final_url:
                policy_link = candidate
                break
        if policy_link:
            final_url, parsed = _retrieve(policy_link, deadline)
        elif not re.search(r"privacy", " ".join(parsed.title), re.I):
            raise PolicyFetchError(
                "No same-host privacy policy link was found. Supply a direct policy URL or paste text."
            )
    text = "\n".join(" ".join(line.split()) for line in "".join(parsed.text).splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text or len(text) > 100_000:
        raise PolicyFetchError("The policy is empty or exceeds the text limit. Paste a smaller policy.")
    sha256 = digest(text)
    return PolicySnapshot(
        id="policy-" + sha256[:16], provenance="public-html-retrieval-v1",
        url=original, final_url=final_url, fetched_at=datetime.now(UTC), sha256=sha256,
        normalized_text=text, title=" ".join(" ".join(parsed.title).split())[:300],
        locale=parsed.language or "und", extraction_version="html-text-v1",
    )
