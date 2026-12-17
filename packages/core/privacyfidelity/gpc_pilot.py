"""Opt-in, passive GPC measurement. Each round uses two controls and one signal visit."""

from __future__ import annotations

import csv
import hashlib
import io
import ipaddress
import json
import os
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from functools import lru_cache
from importlib.metadata import version as package_version
from importlib.resources import files
from pathlib import Path
from threading import Lock
from typing import Literal
from urllib.parse import urlsplit

from playwright.sync_api import Browser, Request, sync_playwright
from publicsuffixlist import PublicSuffixList
from pydantic import BaseModel, ConfigDict, Field

from . import __version__
from .gpc_demo import GPC_INIT_SCRIPT
from .gpc_measurement import ArmResult as ArmResult
from .gpc_measurement import Measurement, Role, measure, schedule
from .gpc_measurement import classify as classify
from .policy_fetch import resolve_public
from .runtime import ROOT

MAX_SITES = 500
MAX_INPUT_BYTES = 1_000_000
HOST_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9-]{1,63}\.)*[a-z0-9-]{1,63}$")
PSL = PublicSuffixList()
PSL_HASH = hashlib.sha256(
    files("publicsuffixlist").joinpath("public_suffix_list.dat").read_bytes()
).hexdigest()
LIMITATIONS = [
    "Passive page load only: no clicks, consent-banner choices, sign-in, forms or scrolling. "
    "Opt-outs applied later in a session or on the server are not observed.",
    "Contact with a listed advertising host while the signal is present is a review signal, not proof "
    "of a sale or share: the vendor also receives the signal and may honor it, and the request may be "
    "permitted for other purposes.",
    "Host classification depends entirely on the user-supplied domain list and its quality.",
    "Site boundaries follow the pinned Public Suffix List. They do not establish common ownership.",
    "State GPC laws apply to covered businesses and residents; this run does not establish that any law applies "
    "to a site or that the site violated it.",
    "Browser signals are emulated. A valid round is a time-limited observation and may miss transient cookies.",
    "Chromium has no built-in GPC setting; the signal is emulated with the Sec-GPC header and the "
    "navigator.globalPrivacyControl property.",
]


class SiteEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(max_length=2048)
    policy_url: str | None = Field(default=None, max_length=2048)
    policy_quote: str | None = Field(default=None, max_length=600)


class WellKnownGpc(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: int | None
    gpc: bool | None
    note: str


class SiteResult(Measurement):
    model_config = ConfigDict(extra="forbid")
    url: str
    host: str
    policy_url: str | None
    policy_quote: str | None
    well_known: WellKnownGpc
    arms: list[ArmResult]
    order: list[Role]
    checked_at: datetime


class PilotRun(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["2.0.0"] = "2.0.0"
    template: Literal["public-gpc-pilot-v2"] = "public-gpc-pilot-v2"
    software_version: str = __version__
    suffix_version: str = package_version("publicsuffixlist")
    suffix_sha256: str = PSL_HASH
    round_number: int
    seed: int
    pause_ms: int
    workers: int
    region: str
    runner_sha256: str

    browser_version: str
    started_at: datetime
    finished_at: datetime
    settle_ms: int
    sites_sha256: str
    listed_domains_sha256: str | None
    listed_domain_count: int
    results: list[SiteResult]
    limitations: list[str] = Field(default_factory=lambda: list(LIMITATIONS))


def _host_ok(host: str) -> bool:
    return bool(HOST_RE.match(host))


def validate_target(url: str, allow_local: bool = False) -> str:
    """Return the lowercase hostname of an acceptable public https target, else raise ValueError."""
    if any(ord(ch) < 33 or ch == chr(92) for ch in url):
        raise ValueError("Unexpected whitespace or backslash in URL.")
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if parts.username is not None or parts.password is not None:
        raise ValueError("Credentials in URLs are not allowed.")
    if allow_local:
        if parts.scheme not in ("http", "https") or host not in ("127.0.0.1", "localhost"):
            raise ValueError("Local test targets must be 127.0.0.1 or localhost.")
        return host
    if parts.scheme != "https" or parts.port not in (None, 443):
        raise ValueError("Only https targets on the default port are allowed.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("IP-address targets are not allowed.")
    if (
        not _host_ok(host)
        or "." not in host
        or host.endswith((".local", ".internal", ".localhost", ".lan", ".home", ".corp"))
        or host == "localhost"
    ):
        raise ValueError("Target must be a public DNS hostname.")
    return host


@lru_cache(maxsize=4096)
def site_base(host: str) -> str:
    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        return PSL.privatesuffix(host.lower().rstrip(".")) or host.lower().rstrip(".")


def _matches(host: str, domains: set[str]) -> bool:
    labels = host.split(".")
    return any(".".join(labels[i:]) in domains for i in range(len(labels)))


def _read_bounded(path: Path) -> bytes:
    with path.open("rb") as stream:
        raw = stream.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError("Input file exceeds the 1 MB limit.")
    return raw


def load_sites(path: Path, max_sites: int = 100, allow_local: bool = False) -> tuple[list[SiteEntry], str]:
    """Read a CSV with a ``url`` column and optional ``policy_url`` and ``policy_quote`` columns."""
    if not 1 <= max_sites <= MAX_SITES:
        raise ValueError(f"max_sites must be between 1 and {MAX_SITES}.")
    raw = _read_bounded(path)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if not reader.fieldnames or "url" not in reader.fieldnames:
        raise ValueError("The sites file needs a header row with a url column.")
    sites: list[SiteEntry] = []
    seen: set[str] = set()
    for row in reader:
        url = (row.get("url") or "").strip()
        if not url or url.startswith("#"):
            continue
        validate_target(url, allow_local)
        if url in seen:
            continue
        seen.add(url)
        sites.append(
            SiteEntry(
                url=url,
                policy_url=(row.get("policy_url") or "").strip() or None,
                policy_quote=(row.get("policy_quote") or "").strip() or None,
            )
        )
        if len(sites) > max_sites:
            raise ValueError(f"More than {max_sites} sites listed; raise --max-sites deliberately.")
    if not sites:
        raise ValueError("No sites listed.")
    return sites, hashlib.sha256(raw).hexdigest()


def load_listed_domains(path: Path) -> tuple[set[str], str]:
    """Read one hostname per line (``#`` starts a comment). A host matches itself and its subdomains."""
    raw = _read_bounded(path)
    domains: set[str] = set()
    for line in raw.decode("utf-8-sig").splitlines():
        entry = line.split("#", 1)[0].strip().lower().lstrip(".")
        if not entry:
            continue
        if not _host_ok(entry) or (entry != "localhost" and not PSL.privatesuffix(entry)):
            raise ValueError("The domain list contains an invalid hostname.")
        domains.add(entry)
    if not domains:
        raise ValueError("The domain list is empty.")
    return domains, hashlib.sha256(raw).hexdigest()


def _well_known(browser: Browser, url: str) -> WellKnownGpc:
    parts = urlsplit(url)
    target = f"{parts.scheme}://{parts.netloc}/.well-known/gpc.json"
    context = browser.new_context(service_workers="block", accept_downloads=False)
    try:
        response = context.request.get(target, timeout=10_000, max_redirects=0, headers={"Sec-GPC": "1"})
        body = response.body()[:10_001]
        if response.status != 200:
            return WellKnownGpc(status=response.status, gpc=None, note="No well-known GPC declaration found.")
        if len(body) > 10_000:
            return WellKnownGpc(status=200, gpc=None, note="Declaration too large; ignored.")
        data = json.loads(body.decode("utf-8"))
        claim = data.get("gpc") if isinstance(data, dict) else None
        if isinstance(claim, bool):
            return WellKnownGpc(
                status=200,
                gpc=claim,
                note="Site declares GPC support." if claim else "Site declares it does not support GPC.",
            )
        return WellKnownGpc(status=200, gpc=None, note="Declaration present but has no boolean gpc field.")
    except Exception:
        return WellKnownGpc(status=None, gpc=None, note="Declaration request failed; details suppressed.")
    finally:
        context.close()


def _tag(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _listed_key(host: str, listed: set[str]) -> str:
    # Preserve exact identity without exporting arbitrary per-visitor subdomains.
    labels = host.split(".")
    for i in range(len(labels)):
        parent = ".".join(labels[i:])
        if parent in listed:
            return parent if i == 0 else _tag(host) + "." + parent
    raise ValueError("No matching listed suffix.")


def _visit(
    browser: Browser,
    url: str,
    arm: Role,
    base: str,
    listed: set[str],
    settle_ms: int,
    allow_local: bool = False,
) -> ArmResult:
    from playwright.sync_api import Route
    from playwright.sync_api import TimeoutError as PlaywrightTimeout

    start = time.monotonic()
    signal = arm == "gpc_on"
    hosts: set[str] = set()
    status = None
    context = browser.new_context(
        service_workers="block",
        accept_downloads=False,
        extra_http_headers={"Sec-GPC": "1"} if signal else None,
        viewport={"width": 1280, "height": 800},
    )

    def failed(reason: str) -> ArmResult:
        return ArmResult(
            arm=arm,
            loaded=False,
            final_host=None,
            signal_header_sent=None,
            signal_visible_to_page=None,
            third_party_hosts=[],
            listed_hosts=[],
            listed_cookies=[],
            cookie_count=0,
            failure=reason,
            http_status=status,
            elapsed_ms=round((time.monotonic() - start) * 1000),
        )

    denied_navigation = False
    try:
        if signal:
            context.add_init_script(GPC_INIT_SCRIPT)
        page = context.new_page()
        page.set_default_timeout(10_000)

        def restrict(route: Route) -> None:
            nonlocal denied_navigation
            req = route.request
            parts = urlsplit(req.url)
            host = (parts.hostname or "").lower().rstrip(".")
            main = req.is_navigation_request() and req.frame == page.main_frame
            # No private names, credentials, nonstandard ports or out-of-scope top-level redirects.
            try:
                if allow_local:
                    allowed = host in {"localhost", "127.0.0.1"} and parts.scheme in ("http", "https")
                else:
                    validate_target(f"{parts.scheme}://{parts.netloc}/")
                    allowed = True
                if req.is_navigation_request() and (
                    req.method != "GET" or (main and site_base(host) != base)
                ):
                    allowed = False
            except ValueError:
                allowed = False
            if not allowed:
                if main:
                    denied_navigation = True
                route.abort("blockedbyclient")
                return
            route.continue_()

        def record(request: Request) -> None:
            host = (urlsplit(request.url).hostname or "").lower().rstrip(".")
            if host and site_base(host) != base and _matches(host, listed):
                hosts.add(_listed_key(host, listed))

        context.route("**/*", restrict)
        # Only count responding hosts. Aborted requests cannot establish contact.
        context.on("response", lambda res: record(res.request))
        response = page.goto(url, wait_until="domcontentloaded", timeout=25_000)
        if not response:
            return failed("missing_response")
        status = response.status
        if not response.ok:
            return failed(f"http_{status}")
        if "html" not in response.headers.get("content-type", "").lower():
            return failed("non_html")
        # Only the final document header is inspected. Unknown values cannot pass as "off".
        value = response.request.header_value("sec-gpc")
        header = False if value is None else True if value == "1" else None
        page.wait_for_timeout(settle_ms)
        final = urlsplit(page.url)
        final_host = (final.hostname or "").lower().rstrip(".")
        if denied_navigation or site_base(final_host) != base or urlsplit(response.url)[:3] != final[:3]:
            return failed("navigation_changed")
        if page.locator("body").count() != 1:
            return failed("empty_document")
        if re.search(
            r"just a moment|access denied|captcha|are you (a )?human|robot check|"
            r"verify (you are|your identity)|security check|request blocked|attention required|pardon our interruption",
            page.title(),
            re.I,
        ):
            return failed("challenge")
        if page.locator('iframe[src*="challenges.cloudflare.com"], #challenge-running, #px-captcha').count():
            return failed("challenge")
        visible = page.evaluate("""() => {
            const value = navigator.globalPrivacyControl;
            return value === true ? true : value === false || value === undefined ? false : null;
        }""")
        cookies = context.cookies()
        cookie_keys: set[str] = set()
        for cookie in cookies:
            domain = cookie["domain"].strip(".").lower()
            if site_base(domain) != base and _matches(domain, listed):
                cookie_keys.add(_tag(cookie["name"]) + "@" + _listed_key(domain, listed))
        return ArmResult(
            arm=arm,
            loaded=True,
            final_host=final_host,
            signal_header_sent=header,
            signal_visible_to_page=visible,
            third_party_hosts=sorted(hosts),
            listed_hosts=sorted(hosts),
            listed_cookies=sorted(cookie_keys),
            cookie_count=len(cookies),
            http_status=status,
            elapsed_ms=round((time.monotonic() - start) * 1000),
            landing_sha256=_tag(final_host + final.path),
        )
    except PlaywrightTimeout:
        return failed("timeout")
    except Exception:
        return failed("navigation_changed" if denied_navigation else "capture_error")
    finally:
        context.close()


def runner_hash() -> str:
    return _tag(
        "".join(
            Path(__file__).with_name(filename).read_text(encoding="utf-8")
            for filename in ["gpc_pilot.py", "gpc_measurement.py", "gpc_demo.py"]
        )
    )


def run_pilot(
    sites: list[SiteEntry],
    sites_sha256: str,
    listed: set[str] | None,
    listed_sha256: str | None,
    settle_ms: int = 5000,
    pause_ms: int = 2000,
    allow_local: bool = False,
    *,
    round_number: int = 1,
    seed: int = 20261216,
    region: str = "unverified",
    workers: int = 1,
    declarations: bool = True,
    progress: Callable[[SiteResult], None] | None = None,
) -> PilotRun:
    from concurrent.futures import ThreadPoolExecutor

    if not 1000 <= settle_ms <= 30_000 and not allow_local:
        raise ValueError("settle_ms must be between 1000 and 30000.")
    if not 1 <= workers <= 4 or not 0 <= pause_ms <= 60_000 or not 1 <= len(sites) <= MAX_SITES:
        raise ValueError("Invalid worker, pause or site count.")
    started = datetime.now(UTC)
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / ".browsers"))
    orders = schedule(len(sites), seed, round_number)
    targets = [validate_target(site.url, allow_local) for site in sites]
    if any(urlsplit(site.url).query or urlsplit(site.url).fragment for site in sites):
        raise ValueError("Use a public page without query parameters or fragments.")
    if len({site_base(t) for t in targets}) != len(sites):
        raise ValueError("Use one page per registrable site.")
    fingerprint = runner_hash()
    dns_lock = Lock()

    def batch(worker: int) -> tuple[str, list[tuple[int, SiteResult]]]:
        results: list[tuple[int, SiteResult]] = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, chromium_sandbox=True)
            try:
                for index in range(worker, len(sites), workers):
                    if results and pause_ms:
                        time.sleep(pause_ms / 1000)
                    site, host = sites[index], targets[index]
                    arms: list[ArmResult] = []
                    declaration = WellKnownGpc(status=None, gpc=None, note="Not requested.")
                    dns_ready = True
                    if not allow_local:
                        try:
                            with dns_lock:
                                resolve_public(host, 443, time.monotonic() + 6)
                        except ValueError:
                            dns_ready = False
                    if dns_ready:
                        for role in orders[index]:
                            visit = _visit(
                                browser,
                                site.url,
                                role,
                                site_base(host),
                                listed or set(),
                                settle_ms,
                                allow_local,
                            )
                            arms.append(visit)
                            if visit.failure:
                                break  # No retry or further requests to a blocked or failed site.
                        if declarations and all(a.loaded for a in arms):
                            declaration = _well_known(browser, site.url)
                    outcome = measure(arms, bool(listed))
                    if not arms or any(a.failure for a in arms):
                        outcome = Measurement(
                            verdict="load_failed",
                            explanation=(
                                arms[-1].failure or "load_failed"
                                if arms
                                else "dns_unavailable_or_out_of_scope"
                            ),
                        )
                    result = SiteResult(
                        **site.model_dump(),
                        host=host,
                        order=list(orders[index]),
                        well_known=declaration,
                        arms=arms,
                        **outcome.model_dump(),
                        checked_at=datetime.now(UTC),
                    )
                    results.append((index, result))
                    if progress:
                        progress(result)
                return browser.version, results
            finally:
                browser.close()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        chunks = list(pool.map(batch, range(min(workers, len(sites)))))
    versions = {v for v, _ in chunks}
    if len(versions) != 1 or fingerprint != runner_hash():
        raise ValueError("Measurement code or browser changed during collection.")
    ordered = sorted(record for _, rows in chunks for record in rows)
    return PilotRun(
        browser_version=versions.pop(),
        started_at=started,
        finished_at=datetime.now(UTC),
        settle_ms=settle_ms,
        sites_sha256=sites_sha256,
        listed_domains_sha256=listed_sha256,
        listed_domain_count=len(listed or ()),
        results=[r for _, r in ordered],
        round_number=round_number,
        seed=seed,
        workers=workers,
        region=region,
        pause_ms=pause_ms,
        runner_sha256=fingerprint,
    )


def write_outputs(run: PilotRun, output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "gpc-pilot.json"
    csv_path = output_dir / "gpc-pilot-summary.csv"
    if json_path.exists() or csv_path.exists():
        raise ValueError("Choose a new folder for each round.")
    with json_path.open("x", encoding="utf-8") as f:
        f.write(run.model_dump_json(indent=2) + "\n")
    with csv_path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "host",
                "round",
                "order",
                "attempted",
                "valid",
                "verdict",
                "reason",
                "reference_hosts",
                "host_off_off",
                "host_off_on",
                "new_hosts_on",
                "reference_cookies",
                "cookie_off_off",
                "cookie_off_on",
                "new_cookies_on",
            ]
        )
        for r in run.results:
            values: list[int | bool | None] = []
            for metric in (r.hosts, r.cookies):
                values.extend(
                    [metric.baseline_count, metric.off_repeat, metric.with_signal, metric.new_with_signal]
                    if metric
                    else [None] * 4
                )
            writer.writerow(
                [
                    r.host,
                    run.round_number,
                    " ".join(r.order),
                    len(r.arms),
                    r.valid,
                    r.verdict,
                    r.explanation,
                    *values,
                ]
            )
    return json_path, csv_path
