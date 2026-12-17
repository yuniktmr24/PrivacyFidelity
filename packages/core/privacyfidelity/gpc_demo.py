"""Fixed synthetic Global Privacy Control (GPC) adapter: owned fixture only, never public targets.

The test compares two fresh browser contexts against the bundled storefront: one without the
opt-out signal (positive control) and one that sends it through both channels defined by the GPC
specification, the ``Sec-GPC: 1`` request header and ``navigator.globalPrivacyControl``. Evidence
records only logical endpoint names, cookie names with fixture-manifest categories and signal
verification flags. Cookie values, headers and request bodies are never exported.
"""
from __future__ import annotations

import hashlib
import json
import os
from contextlib import contextmanager
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from threading import Thread
from typing import Iterator, Literal
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import Route, sync_playwright
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import __version__
from .contracts import digest
from .policy_contracts import PolicyAnalysis, PolicyCandidate, PolicySnapshot, ReviewEvent
from .runtime import ROOT, _video_caption

STATEMENT = ('We honor Global Privacy Control signals as a request to opt out of the sale or '
             'sharing of your personal information.')
GPC_INIT_SCRIPT = ("Object.defineProperty(Navigator.prototype, 'globalPrivacyControl', "
                   "{get: () => true, configurable: true});")
Arm = Literal['gpc_off', 'gpc_on']
ARMS: tuple[Arm, Arm] = ('gpc_off', 'gpc_on')
CookieName = Literal['pf_ad', 'pf_ad_srv', 'pf_essential']
# Fixture manifest: categories are declared by the owned fixture, not inferred from names or domains.
COOKIE_CATEGORIES: dict[str, Literal['advertising', 'essential']] = {
    'pf_ad': 'advertising', 'pf_ad_srv': 'advertising', 'pf_essential': 'essential'}
ADVERTISING_ENDPOINT = '/ad-pixel'
LIMITATIONS = [
    'Only the owned synthetic storefront is tested; no conclusion applies to any real website.',
    'Chromium has no built-in GPC setting. The signal is emulated with the Sec-GPC request header '
    'and the navigator.globalPrivacyControl property, as defined by the GPC specification.',
    'Advertising purpose is declared by the fixture manifest; real sites need independent classification.',
    'Cookies are sampled once after a bounded window and can miss transient writes.',
    'Browser evidence cannot show server-side sale, sharing or downstream use of personal information.',
    'One bounded run is not general reliability, legal compliance or independent validation.',
    'Hashes detect changes but do not authenticate evidence origin.',
]


class GpcPlan(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal['1.0.0'] = '1.0.0'
    template: Literal['synthetic-gpc-v1'] = 'synthetic-gpc-v1'
    target: Literal['bundled_synthetic_app'] = 'bundled_synthetic_app'
    source: Literal['reviewed_analysis', 'fixed_synthetic_statement']
    source_analysis_id: str | None = None
    source_policy: PolicySnapshot | None = None
    original_candidate: PolicyCandidate | None = None
    review: ReviewEvent | None = None
    tested_statement: str = STATEMENT
    arms: list[Arm] = Field(default_factory=lambda: list(ARMS))
    observation_ms: Literal[500] = 500
    steps: list[str] = Field(default_factory=lambda: [
        'Open the owned storefront in a fresh browser context without an opt-out signal (positive control).',
        'Open it again in a separate fresh context that sends Sec-GPC: 1 and exposes navigator.globalPrivacyControl.',
        'After a bounded window, record advertising endpoint requests and cookie names in each context.',
        'Report a contradiction only if advertising activity occurs while the signal is verifiably present.',
    ])
    limitations: list[str] = Field(default_factory=lambda: list(LIMITATIONS))

    @model_validator(mode='after')
    def provenance_is_complete(self) -> GpcPlan:
        reviewed = (self.source_analysis_id, self.source_policy, self.original_candidate, self.review)
        if self.source == 'reviewed_analysis' and any(v is None for v in reviewed):
            raise ValueError('A reviewed plan must carry its analysis, policy, candidate and review.')
        if self.source == 'fixed_synthetic_statement' and any(v is not None for v in reviewed):
            raise ValueError('A fixed synthetic plan cannot claim review provenance.')
        if self.tested_statement != STATEMENT or self.arms != ['gpc_off', 'gpc_on']:
            raise ValueError('Only the fixed GPC statement and two-arm design are supported.')
        return self


class GpcCookie(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: CookieName
    category: Literal['advertising', 'essential']


class GpcArmObservation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str
    arm: Arm
    event_time: datetime
    page_loaded: bool
    signal_header_sent: bool
    signal_visible_to_page: bool
    advertising_requests: list[Literal['/ad-pixel']] = Field(max_length=4)
    cookies: list[GpcCookie] = Field(max_length=3)
    artifact_hash: str = Field(pattern=r'^[a-f0-9]{64}$')

    def payload_hash(self) -> str:
        return digest(json.dumps(self.model_dump(mode='json', exclude={'artifact_hash'}), sort_keys=True))

    @property
    def advertising_activity(self) -> list[str]:
        activity = [f'request {path}' for path in sorted(set(self.advertising_requests))]
        activity += [f'cookie {c.name}' for c in self.cookies if c.category == 'advertising']
        return activity

    @model_validator(mode='after')
    def validate_hash(self) -> GpcArmObservation:
        names = [c.name for c in self.cookies]
        if len(set(names)) != len(names) or any(COOKIE_CATEGORIES[c.name] != c.category for c in self.cookies):
            raise ValueError('Duplicate cookie or category outside the fixture manifest')
        if self.artifact_hash != self.payload_hash():
            raise ValueError('Invalid GPC evidence hash')
        return self


class GpcEvidence(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal['1.0.0'] = '1.0.0'
    run_id: str
    observations: list[GpcArmObservation] = Field(max_length=2)
    observation_ms: Literal[500] = 500
    failures: list[str]
    browser_version: str
    software_version: str = __version__


class GpcFinding(BaseModel):
    model_config = ConfigDict(extra='forbid')
    verdict: Literal['contradicted', 'consistent_under_tested_conditions', 'inconclusive']
    activity_with_signal: list[str]
    activity_without_signal: list[str]
    evidence_ids: list[str]
    explanation: str


class GpcVideo(BaseModel):
    model_config = ConfigDict(extra='forbid')
    arm: Arm
    sha256: str
    bytes: int


class GpcResult(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal['1.0.0'] = '1.0.0'
    id: str
    completed_at: datetime
    fixture_mode: Literal['correct', 'fault']
    plan: GpcPlan
    evidence: GpcEvidence
    finding: GpcFinding
    videos: list[GpcVideo] = Field(default_factory=list)


def preview(analysis: PolicyAnalysis, candidate_id: str) -> GpcPlan:
    """Build a plan only from a confirmed or corrected review of the exact synthetic statement."""
    original = next((c for c in analysis.commitments if c.id == candidate_id), None)
    review = next((r for r in reversed(analysis.reviews) if r.candidate_id == candidate_id), None)
    if original is None or review is None or review.decision == 'excluded':
        raise ValueError('Confirm or correct this statement before previewing; excluded statements cannot run.')
    c = review.interpretation
    condition = (c.condition or '').casefold()
    if not (c.source_span.exact_text == STATEMENT and c.actor == 'we'
            and c.action in ('share', 'sell', 'sell or share')
            and c.data_categories == ['personal information'] and c.modality == 'prohibit'
            and 'global privacy control' in condition
            and not c.exceptions and not c.temporal_constraints and not c.unresolved_references):
        raise ValueError('Only the exact reviewed GPC sample has an adapter. The review must record a '
                         'prohibition on selling or sharing personal information conditioned on a '
                         'Global Privacy Control signal; other statements are not coerced to match.')
    return GpcPlan(source='reviewed_analysis', source_analysis_id=analysis.id,
                   source_policy=analysis.document, original_candidate=original, review=review)


def fixed_plan() -> GpcPlan:
    """Plan for the command-line demo: the fixed sample statement, with no review provenance."""
    plan = GpcPlan(source='fixed_synthetic_statement')
    plan.limitations.append('Command-line demo: the statement is fixed, not taken from a reviewed analysis.')
    return plan


def assess(evidence: GpcEvidence) -> GpcFinding:
    """Deterministic oracle over evidence only; it never reads the fixture mode."""
    evidence = GpcEvidence.model_validate_json(evidence.model_dump_json())
    arms = {o.arm: o for o in evidence.observations}

    def inconclusive(reason: str) -> GpcFinding:
        return GpcFinding(verdict='inconclusive', activity_with_signal=[], activity_without_signal=[],
                          evidence_ids=[o.id for o in evidence.observations], explanation=reason)

    if evidence.failures or set(arms) != {'gpc_off', 'gpc_on'} or len(evidence.observations) != 2:
        return inconclusive('A run failed or an arm is missing; no consistency conclusion is supported.')
    off, on = arms['gpc_off'], arms['gpc_on']
    if not (off.page_loaded and on.page_loaded):
        return inconclusive('The page did not finish loading in both arms.')
    if off.signal_header_sent or off.signal_visible_to_page:
        return inconclusive('The control arm carried an opt-out signal, so the arms are not comparable.')
    if not (on.signal_header_sent and on.signal_visible_to_page):
        return inconclusive('The opt-out signal was not verified through both the header and the page property.')
    without, with_signal = off.advertising_activity, on.advertising_activity
    ids = [off.id, on.id]
    if not without:
        return GpcFinding(verdict='inconclusive', activity_with_signal=with_signal,
                          activity_without_signal=[], evidence_ids=ids,
                          explanation='No advertising activity occurred without the signal (positive control '
                                      'absent), so honoring the signal cannot be distinguished from inactivity.')
    if with_signal:
        return GpcFinding(verdict='contradicted', activity_with_signal=with_signal,
                          activity_without_signal=without, evidence_ids=ids,
                          explanation='Advertising activity occurred while the opt-out signal was verifiably present.')
    return GpcFinding(verdict='consistent_under_tested_conditions', activity_with_signal=[],
                      activity_without_signal=without, evidence_ids=ids,
                      explanation='Advertising activity seen without the signal did not occur when the signal was present.')


@contextmanager
def fixture_server(mode: Literal['correct', 'fault']) -> Iterator[str]:
    if mode not in ('correct', 'fault'):
        raise ValueError('Unknown synthetic variant')
    faulty = mode == 'fault'
    body = (files('privacyfidelity').joinpath('fixtures/gpc.html').read_text(encoding='utf-8')
            .replace('__STATEMENT__', STATEMENT).replace('__FAULTY__', 'true' if faulty else 'false')
            .encode('utf-8'))

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == '/':
                self.send_response(200)
                if faulty or self.headers.get('Sec-GPC') != '1':
                    self.send_header('Set-Cookie', 'pf_ad_srv=1; Path=/; SameSite=Lax')
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; "
                                 "style-src 'unsafe-inline'; connect-src 'self'; form-action 'none'")
                self.end_headers()
                self.wfile.write(body)
            elif self.path == ADVERTISING_ENDPOINT:
                self.send_response(204)
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
            else:
                self.send_error(404)

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = True
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}'
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def execute(plan: GpcPlan, mode: Literal['correct', 'fault'], video_root: Path | None = None) -> GpcResult:
    plan = GpcPlan.model_validate(plan.model_dump())  # Reject construct/copy bypasses at the boundary.
    if mode not in ('correct', 'fault'):
        raise ValueError('Unknown synthetic variant')
    run_id = str(uuid4())
    video_dir = video_root / run_id if video_root is not None else None
    if video_dir:
        video_dir.mkdir(parents=True, exist_ok=True)
    observations: list[GpcArmObservation] = []
    failures: list[str] = []
    version = 'unavailable'
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    try:
        with fixture_server(mode) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, chromium_sandbox=True)
            version = browser.version
            try:
                for arm in plan.arms:
                    signal = arm == 'gpc_on'
                    context = browser.new_context(
                        service_workers='block', accept_downloads=False,
                        viewport={'width': 960, 'height': 640},
                        extra_http_headers={'Sec-GPC': '1'} if signal else None,
                        record_video_dir=video_dir,
                        record_video_size={'width': 960, 'height': 640} if video_dir else None)
                    if signal:
                        context.add_init_script(GPC_INIT_SCRIPT)
                    page = None
                    header_seen: list[bool] = []
                    ad_requests: list[Literal['/ad-pixel']] = []
                    try:
                        def gate(route: Route) -> None:
                            parsed = urlsplit(route.request.url)
                            if (parsed.scheme + '://' + parsed.netloc != origin or parsed.query
                                    or route.request.method != 'GET'):
                                failures.append(f'{arm}: unexpected destination blocked; details suppressed.')
                                route.abort('blockedbyclient')
                            elif parsed.path == '/':
                                header_seen.append(route.request.headers.get('sec-gpc') == '1')
                                route.continue_()
                            elif parsed.path == ADVERTISING_ENDPOINT:
                                ad_requests.append('/ad-pixel')
                                route.continue_()
                            else:
                                failures.append(f'{arm}: unexpected fixture request blocked; details suppressed.')
                                route.abort('blockedbyclient')

                        context.route('**/*', gate)
                        context.route_web_socket('**/*', lambda ws: ws.close())
                        page = context.new_page()
                        page.set_default_timeout(3000)
                        page.set_default_navigation_timeout(5000)
                        page.goto(origin + '/', wait_until='load')
                        if video_dir:
                            _video_caption(page, 'Recording guide: ' + (
                                'opt-out signal ON (Sec-GPC header and page property).' if signal
                                else 'opt-out signal OFF (positive control).'))
                            page.wait_for_timeout(1200)
                        page.locator('#status').filter(has_text='Page loaded').wait_for()
                        page.wait_for_timeout(plan.observation_ms)
                        visible = page.locator('#signal').inner_text(timeout=1000) == 'detected'
                        cookies = sorted({c['name'] for c in context.cookies()} & set(COOKIE_CATEGORIES))
                        provisional = GpcArmObservation.model_construct(
                            id=f'{run_id}-{arm}', arm=arm, event_time=datetime.now(UTC), page_loaded=True,
                            signal_header_sent=bool(header_seen) and all(header_seen),
                            signal_visible_to_page=visible, advertising_requests=list(ad_requests),
                            cookies=[GpcCookie(name=n, category=COOKIE_CATEGORIES[n]) for n in cookies],  # type: ignore[arg-type]
                            artifact_hash='0' * 64)
                        observations.append(GpcArmObservation.model_validate(
                            {**provisional.model_dump(), 'artifact_hash': provisional.payload_hash()}))
                        if video_dir:
                            _video_caption(page, 'Recording guide: evidence captured. See the report for the verdict.')
                            page.wait_for_timeout(2000)
                    except Exception:
                        failures.append(f'{arm}: bounded fixture execution failed; details suppressed.')
                    finally:
                        context.close()
                        if video_dir and page is not None and page.video is not None:
                            page.video.save_as(video_dir / f'{arm}.webm')
                            page.video.delete()
            finally:
                browser.close()
    except Exception:
        failures.append('Fixture runtime unavailable or browser launch failed; details suppressed.')
    evidence = GpcEvidence(run_id=run_id, observations=observations, failures=failures, browser_version=version)
    videos = []
    if video_dir:
        for arm in plan.arms:
            path = video_dir / f'{arm}.webm'
            if path.is_file() and path.stat().st_size:
                videos.append(GpcVideo(arm=arm, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                       bytes=path.stat().st_size))
    return GpcResult(id=run_id, completed_at=datetime.now(UTC), fixture_mode=mode, plan=plan,
                     evidence=evidence, finding=assess(evidence), videos=videos)
