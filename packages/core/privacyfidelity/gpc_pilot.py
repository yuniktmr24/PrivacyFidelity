"""Opt-in public GPC pilot: passive page loads with and without the Global Privacy Control signal.

This is the only public-target runtime in the package and it is gated: the command line refuses to
run without ``--authorize-public-scan`` (AGENTS.md keeps public scans off by default until a human
security review). The runner never clicks, types, submits forms, signs in or accepts banners. For
each listed site it loads the page in two fresh browser contexts, one without the signal (positive
control) and one sending ``Sec-GPC: 1`` with ``navigator.globalPrivacyControl``, and records only
contacted hostnames, cookie names with their domains, signal verification flags and the site's
``/.well-known/gpc.json`` claim. Full URLs, query strings, headers, bodies and cookie values are not
stored. Results are review signals, not legal findings.
"""
from __future__ import annotations

import csv
import hashlib
import io
import ipaddress
import json
import os
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from playwright.sync_api import Browser, Request, sync_playwright
from pydantic import BaseModel, ConfigDict, Field

from . import __version__
from .gpc_demo import ARMS, GPC_INIT_SCRIPT
from .runtime import ROOT

MAX_SITES = 500
MAX_INPUT_BYTES = 1_000_000
HOST_RE = re.compile(r'^(?=.{1,253}$)([a-z0-9-]{1,63}\.)*[a-z0-9-]{1,63}$')
Verdict = Literal['listed_activity_with_signal', 'listed_activity_stopped_with_signal',
                  'no_positive_control', 'unclassified', 'load_failed']
LIMITATIONS = [
    'Passive page load only: no clicks, consent-banner choices, sign-in, forms or scrolling. '
    'Opt-outs applied later in a session or on the server are not observed.',
    'Contact with a listed advertising host while the signal is present is a review signal, not proof '
    'of a sale or share: the vendor also receives the signal and may honor it, and the request may be '
    'permitted for other purposes.',
    'Host classification depends entirely on the user-supplied domain list and its quality.',
    'First-party grouping uses the last two hostname labels, which is wrong for some suffixes (for example co.uk).',
    'State GPC laws apply to covered businesses and residents; this run does not establish that any law applies '
    'to a site or that the site violated it.',
    'Pages vary between loads (ads, experiments, geography); a single pair of loads is a sample, not a measurement '
    'of typical behavior.',
    'Chromium has no built-in GPC setting; the signal is emulated with the Sec-GPC header and the '
    'navigator.globalPrivacyControl property.',
]


class SiteEntry(BaseModel):
    model_config = ConfigDict(extra='forbid')
    url: str = Field(max_length=2048)
    policy_url: str | None = Field(default=None, max_length=2048)
    policy_quote: str | None = Field(default=None, max_length=600)


class WellKnownGpc(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: int | None
    gpc: bool | None
    note: str


class ArmResult(BaseModel):
    model_config = ConfigDict(extra='forbid')
    arm: Literal['gpc_off', 'gpc_on']
    loaded: bool
    final_host: str | None
    signal_header_sent: bool
    signal_visible_to_page: bool
    third_party_hosts: list[str]
    listed_hosts: list[str]
    listed_cookies: list[str]
    cookie_count: int
    failure: str | None = None


class SiteResult(BaseModel):
    model_config = ConfigDict(extra='forbid')
    url: str
    host: str
    policy_url: str | None
    policy_quote: str | None
    well_known: WellKnownGpc
    arms: list[ArmResult]
    verdict: Verdict
    explanation: str
    checked_at: datetime


class PilotRun(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal['1.0.0'] = '1.0.0'
    template: Literal['public-gpc-pilot-v1'] = 'public-gpc-pilot-v1'
    software_version: str = __version__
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
    parts = urlsplit(url.strip())
    host = (parts.hostname or '').lower()
    if parts.username or parts.password:
        raise ValueError('Credentials in URLs are not allowed.')
    if allow_local:
        if parts.scheme not in ('http', 'https') or host not in ('127.0.0.1', 'localhost'):
            raise ValueError('Local test targets must be 127.0.0.1 or localhost.')
        return host
    if parts.scheme != 'https' or parts.port not in (None, 443):
        raise ValueError('Only https targets on the default port are allowed.')
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError('IP-address targets are not allowed.')
    if (not _host_ok(host) or '.' not in host
            or host.endswith(('.local', '.internal', '.localhost', '.lan', '.home', '.corp'))
            or host == 'localhost'):
        raise ValueError('Target must be a public DNS hostname.')
    return host


def site_base(host: str) -> str:
    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        labels = host.split('.')
        return '.'.join(labels[-2:]) if len(labels) >= 2 else host


def _matches(host: str, domains: set[str]) -> bool:
    return any(host == d or host.endswith('.' + d) for d in domains)


def _read_bounded(path: Path) -> bytes:
    with path.open('rb') as stream:
        raw = stream.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError('Input file exceeds the 1 MB limit.')
    return raw


def load_sites(path: Path, max_sites: int = 100, allow_local: bool = False) -> tuple[list[SiteEntry], str]:
    """Read a CSV with a ``url`` column and optional ``policy_url`` and ``policy_quote`` columns."""
    if not 1 <= max_sites <= MAX_SITES:
        raise ValueError(f'max_sites must be between 1 and {MAX_SITES}.')
    raw = _read_bounded(path)
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if not reader.fieldnames or 'url' not in reader.fieldnames:
        raise ValueError('The sites file needs a header row with a url column.')
    sites: list[SiteEntry] = []
    seen: set[str] = set()
    for row in reader:
        url = (row.get('url') or '').strip()
        if not url or url.startswith('#'):
            continue
        validate_target(url, allow_local)
        if url in seen:
            continue
        seen.add(url)
        sites.append(SiteEntry(url=url, policy_url=(row.get('policy_url') or '').strip() or None,
                               policy_quote=(row.get('policy_quote') or '').strip() or None))
        if len(sites) > max_sites:
            raise ValueError(f'More than {max_sites} sites listed; raise --max-sites deliberately.')
    if not sites:
        raise ValueError('No sites listed.')
    return sites, hashlib.sha256(raw).hexdigest()


def load_listed_domains(path: Path) -> tuple[set[str], str]:
    """Read one hostname per line (``#`` starts a comment). A host matches itself and its subdomains."""
    raw = _read_bounded(path)
    domains: set[str] = set()
    for line in raw.decode('utf-8-sig').splitlines():
        entry = line.split('#', 1)[0].strip().lower().lstrip('.')
        if not entry:
            continue
        if not _host_ok(entry):
            raise ValueError('The domain list contains an invalid hostname.')
        domains.add(entry)
    if not domains:
        raise ValueError('The domain list is empty.')
    return domains, hashlib.sha256(raw).hexdigest()


def _visit(browser: Browser, url: str, arm: Literal['gpc_off', 'gpc_on'], base: str,
           listed: set[str], settle_ms: int) -> ArmResult:
    signal = arm == 'gpc_on'
    hosts: set[str] = set()
    context = browser.new_context(service_workers='block', accept_downloads=False,
                                  extra_http_headers={'Sec-GPC': '1'} if signal else None,
                                  viewport={'width': 1280, 'height': 800})
    try:
        if signal:
            context.add_init_script(GPC_INIT_SCRIPT)

        def record(request: Request) -> None:
            host = (urlsplit(request.url).hostname or '').lower()
            if host:
                hosts.add(host)

        context.on('request', record)
        page = context.new_page()
        page.set_default_timeout(10_000)
        response = page.goto(url, wait_until='load', timeout=30_000)
        header_sent = bool(response) and response.request.headers.get('sec-gpc') == '1'  # type: ignore[union-attr]
        page.wait_for_timeout(settle_ms)
        visible = bool(page.evaluate('navigator.globalPrivacyControl === true'))
        final_host = (urlsplit(page.url).hostname or '').lower() or None
        cookies = context.cookies()
        firsts = {base} | ({site_base(final_host)} if final_host else set())
        third = sorted(h for h in hosts if not _matches(h, firsts))
        listed_cookies = sorted({f"{c['name']}@{c['domain'].lstrip('.')}" for c in cookies
                                 if _matches(c['domain'].lstrip('.').lower(), listed)})
        return ArmResult(arm=arm, loaded=bool(response) and response.ok, final_host=final_host,  # type: ignore[union-attr]
                         signal_header_sent=header_sent, signal_visible_to_page=visible,
                         third_party_hosts=third, listed_hosts=[h for h in third if _matches(h, listed)],
                         listed_cookies=listed_cookies, cookie_count=len(cookies))
    except Exception:
        return ArmResult(arm=arm, loaded=False, final_host=None, signal_header_sent=False,
                         signal_visible_to_page=False, third_party_hosts=[], listed_hosts=[],
                         listed_cookies=[], cookie_count=0, failure='Page load or capture failed; details suppressed.')
    finally:
        context.close()


def _well_known(browser: Browser, url: str) -> WellKnownGpc:
    parts = urlsplit(url)
    target = f'{parts.scheme}://{parts.netloc}/.well-known/gpc.json'
    context = browser.new_context(service_workers='block', accept_downloads=False)
    try:
        response = context.request.get(target, timeout=10_000, max_redirects=2,
                                       headers={'Sec-GPC': '1'})
        body = response.body()[:10_001]
        if response.status != 200:
            return WellKnownGpc(status=response.status, gpc=None, note='No well-known GPC declaration found.')
        if len(body) > 10_000:
            return WellKnownGpc(status=200, gpc=None, note='Declaration too large; ignored.')
        data = json.loads(body.decode('utf-8'))
        claim = data.get('gpc') if isinstance(data, dict) else None
        if isinstance(claim, bool):
            return WellKnownGpc(status=200, gpc=claim, note='Site declares GPC support.' if claim
                                else 'Site declares it does not support GPC.')
        return WellKnownGpc(status=200, gpc=None, note='Declaration present but has no boolean gpc field.')
    except Exception:
        return WellKnownGpc(status=None, gpc=None, note='Declaration request failed; details suppressed.')
    finally:
        context.close()


def classify(arms: list[ArmResult], have_list: bool) -> tuple[Verdict, str]:
    by_arm = {a.arm: a for a in arms}
    off, on = by_arm.get('gpc_off'), by_arm.get('gpc_on')
    if off is None or on is None or not (off.loaded and on.loaded):
        return 'load_failed', 'The page did not load in both arms; nothing is concluded.'
    if not have_list:
        return 'unclassified', 'No advertising domain list was supplied; third-party hosts are reported unclassified.'
    if on.listed_hosts or on.listed_cookies:
        return ('listed_activity_with_signal',
                'Listed advertising hosts or cookies appeared while the opt-out signal was sent. '
                'Review manually; this is not proof of a sale or share.')
    if off.listed_hosts or off.listed_cookies:
        return ('listed_activity_stopped_with_signal',
                'Listed advertising activity seen without the signal did not appear when it was sent.')
    return ('no_positive_control',
            'No listed advertising activity appeared in either arm, so the signal\'s effect cannot be assessed.')


def run_pilot(sites: list[SiteEntry], sites_sha256: str, listed: set[str] | None,
              listed_sha256: str | None, settle_ms: int = 5000, pause_ms: int = 2000,
              allow_local: bool = False) -> PilotRun:
    if not 1000 <= settle_ms <= 30_000 and not allow_local:
        raise ValueError('settle_ms must be between 1000 and 30000.')
    started = datetime.now(UTC)
    results: list[SiteResult] = []
    version = 'unavailable'
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, chromium_sandbox=True)
        version = browser.version
        try:
            for index, site in enumerate(sites):
                host = validate_target(site.url, allow_local)
                base = site_base(host)
                arms = [_visit(browser, site.url, arm, base, listed or set(), settle_ms)
                        for arm in ARMS]
                verdict, explanation = classify(arms, listed is not None)
                on = next(a for a in arms if a.arm == 'gpc_on')
                if verdict != 'load_failed' and not (on.signal_header_sent and on.signal_visible_to_page):
                    explanation += ' Signal delivery was not fully verified for this site.'
                results.append(SiteResult(url=site.url, host=host, policy_url=site.policy_url,
                                          policy_quote=site.policy_quote, well_known=_well_known(browser, site.url),
                                          arms=arms, verdict=verdict, explanation=explanation,
                                          checked_at=datetime.now(UTC)))
                if pause_ms and index < len(sites) - 1:
                    time.sleep(pause_ms / 1000)
        finally:
            browser.close()
    return PilotRun(browser_version=version, started_at=started, finished_at=datetime.now(UTC),
                    settle_ms=settle_ms, sites_sha256=sites_sha256, listed_domains_sha256=listed_sha256,
                    listed_domain_count=len(listed or ()), results=results)


def write_outputs(run: PilotRun, output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / 'gpc-pilot.json'
    csv_path = output_dir / 'gpc-pilot-summary.csv'
    json_path.write_text(run.model_dump_json(indent=2) + '\n', encoding='utf-8')
    with csv_path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['url', 'verdict', 'well_known_gpc', 'listed_hosts_without_signal',
                         'listed_hosts_with_signal', 'signal_verified', 'policy_url'])
        for r in run.results:
            arms = {a.arm: a for a in r.arms}
            on = arms['gpc_on']
            writer.writerow([r.url, r.verdict, '' if r.well_known.gpc is None else r.well_known.gpc,
                             ' '.join(arms['gpc_off'].listed_hosts), ' '.join(on.listed_hosts),
                             on.signal_header_sent and on.signal_visible_to_page, r.policy_url or ''])
    return json_path, csv_path
