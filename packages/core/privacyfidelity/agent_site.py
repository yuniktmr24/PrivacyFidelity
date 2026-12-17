"""Read a preauthorized loopback static app and its policy. No proxy, cookies or redirects."""

import http.client
import os
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from .contracts import digest
from .policy_fetch import _HTML

ROOT = re.compile(r"http://127\.0\.0\.1:([1-9][0-9]{3,4})")
PATH = re.compile(r"/[A-Za-z0-9._/-]*")
ASSETS = {
    "stylesheet": (".css",),
    "script": (".js", ".mjs"),
    "image": (".png", ".jpeg", ".jpg", ".webp", ".svg", ".ico"),
    "manifest": (".webmanifest", ".json"),
    "font": (".woff2", ".woff", ".ttf"),
}


class SiteError(ValueError):
    pass


def origins() -> list[str]:
    return [
        s
        for s in os.getenv("PF_AGENT_ORIGINS", "").split(",")
        if (m := ROOT.fullmatch(s)) and 1024 <= int(m[1]) <= 65535
    ]


def address(url: str, expected: str | None = None) -> tuple[str, str]:
    if not url.isascii() or len(url) > 500 or any(ord(ch) <= 32 for ch in url):
        raise SiteError("Enter an approved loopback URL.")
    try:
        parts = urlsplit(url)
    except ValueError:
        raise SiteError("Invalid local address.") from None
    origin = f"http://{parts.netloc}"
    if (
        origin not in origins()
        or (expected and origin != expected)
        or url != origin + parts.path
        or not PATH.fullmatch(parts.path or "/")
        or "//" in parts.path
        or any(part.startswith(".") for part in parts.path.split("/"))
    ):
        raise SiteError("Use an approved local origin without credentials, queries or fragments.")
    return origin, parts.path or "/"


def get(url: str, origin: str, types: tuple[str, ...], limit: int) -> tuple[str, bytes]:
    _, path = address(url, origin)
    client = http.client.HTTPConnection("127.0.0.1", int(origin.rsplit(":", 1)[1]), timeout=3)
    try:
        client.request("GET", path, headers={"Connection": "close", "Accept-Encoding": "identity"})
        response = client.getresponse()
        mime = response.getheader("Content-Type", "").split(";")[0].strip().lower()
        if (
            response.status != 200
            or mime not in types
            or response.getheader("Content-Encoding", "identity") != "identity"
        ):
            raise SiteError(
                "Expected a direct static file. Redirects and unsupported types are blocked."
            )
        data = response.read(limit + 1)
        if len(data) > limit:
            raise SiteError("The local resource exceeds the size limit.")
        return mime, data
    except (OSError, http.client.HTTPException):
        raise SiteError(
            "The local app or policy is unavailable. Check its server and port."
        ) from None
    finally:
        client.close()


class PolicyText(_HTML):
    def handle_data(self, data: str) -> None:
        super().handle_data(re.sub(r"\s+", " ", data))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        super().handle_starttag(tag, attrs)
        if not self.suppressed and tag in ("tr", "td", "th"):
            self.text.append("\n" if tag == "tr" else " ")


def lines_of(text: str) -> list[str]:
    return [" ".join(line.split()) for line in text.splitlines() if line.strip()]


def load_policy(source: str, origin: str) -> tuple[str, str | None, str | None]:
    if not re.match(r"^[a-z]+://", source, re.I):
        return source, None, None
    mime, raw = get(source, origin, ("text/html", "text/plain"), 150000)
    try:
        text = raw.decode("utf-8")
        if mime == "text/html":
            parser = PolicyText()
            parser.feed(text)
            parser.close()
            text = "\n".join(lines_of("".join(parser.text)))
    except (ValueError, AssertionError):
        raise SiteError("Use a UTF-8 policy or paste its text.") from None
    return text, source, digest(raw.decode("utf-8"))


@dataclass
class Site:
    url: str
    origin: str
    html: str
    policy: str
    policy_url: str | None
    policy_file_sha256: str | None
    assets: dict[str, tuple[str, bytes]] = field(default_factory=dict)

    @classmethod
    def load(cls, url: str, source: str) -> "Site":
        origin, path = address(url)
        _, raw = get(url, origin, ("text/html",), 1500000)
        try:
            html = raw.decode("utf-8")
        except UnicodeError:
            raise SiteError("The local application must use UTF-8.") from None
        text, link, sha = load_policy(source.strip(), origin)
        if not text.strip() or len(text.encode()) > 12000 or len(lines_of(text)) > 256:
            raise SiteError("Use a nonempty policy up to 12,000 UTF-8 bytes and 256 paragraphs.")
        return cls(origin + path, origin, html, text, link, sha)

    def asset(self, url: str, kind: str) -> tuple[str, bytes]:
        _, path = address(url, self.origin)
        if kind not in ASSETS or not path.lower().endswith(ASSETS[kind]):
            raise SiteError("Unsupported app resource.")
        if url not in self.assets:
            if (
                len(self.assets) >= 40
                or sum(len(data) for _, data in self.assets.values()) >= 6000000
            ):
                raise SiteError("Too many static resources.")
            allowed = {
                "script": ("application/javascript", "text/javascript"),
                "stylesheet": ("text/css",),
                "manifest": ("application/manifest+json", "application/json"),
                "image": ("image/png", "image/jpeg", "image/webp", "image/svg+xml", "image/x-icon"),
                "font": ("font/woff", "font/woff2", "font/ttf"),
            }
            self.assets[url] = get(url, self.origin, allowed[kind], 1000000)
        return self.assets[url]
