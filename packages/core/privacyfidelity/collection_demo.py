"""Fixed synthetic collection adapter: field-name evidence, never real inputs or public targets."""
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
from typing import Iterator, Literal, Sequence
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import Route, sync_playwright
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import __version__
from .contracts import digest
from .policy_contracts import PolicyAnalysis, PolicyCandidate, PolicySnapshot, ReviewEvent
from .runtime import ROOT, _video_caption

STATEMENT = 'We collect only your email address to send a receipt.'
LIMITATIONS = [
    'Only the owned synthetic receipt form is tested; the source website remains untested.',
    'The exact sample explicitly says email only. A non-exclusive collection statement cannot support this oracle.',
    'Evidence records JSON field names and a fixture destination, not request values, headers or credentials.',
    'This tests one JSON submission, not headers, transport metadata, all collection channels, purpose fulfillment or downstream processing.',
    'A received receipt request does not establish that an email was sent.',
    'One bounded run is not general reliability, compliance or independent validation.',
    'Hashes detect changes but do not authenticate evidence origin.',
]


class CollectionPlan(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal['1.0.0'] = '1.0.0'
    template: Literal['synthetic-collection-v1'] = 'synthetic-collection-v1'
    target: Literal['bundled_synthetic_app'] = 'bundled_synthetic_app'
    source_analysis_id: str
    source_policy: PolicySnapshot
    original_candidate: PolicyCandidate
    review: ReviewEvent
    tested_statement: Literal['We collect only your email address to send a receipt.'] = 'We collect only your email address to send a receipt.'
    allowed_fields: list[Literal['email']] = ['email']
    observation_ms: Literal[500] = 500
    steps: list[str] = Field(default_factory=lambda: [
        'Open the owned receipt form in a fresh browser context.',
        'Enter a fixed synthetic email address and submit once.',
        'Capture JSON field names and verify the fixture response within a bounded window.',
        'Compare transmitted fields with the explicit email-only scope.',
    ])
    limitations: list[str] = Field(default_factory=lambda: list(LIMITATIONS))


class FieldObservation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str
    event_time: datetime
    method: Literal['POST'] = 'POST'
    destination: Literal['owned synthetic fixture /receipt'] = 'owned synthetic fixture /receipt'
    fields: list[Literal['email', 'device_id']] = Field(max_length=2)
    artifact_hash: str = Field(pattern=r'^[a-f0-9]{64}$')

    def payload_hash(self) -> str:
        return digest(json.dumps(self.model_dump(mode='json', exclude={'artifact_hash'}), sort_keys=True))

    @model_validator(mode='after')
    def validate_hash(self) -> FieldObservation:
        if len(set(self.fields)) != len(self.fields) or self.artifact_hash != self.payload_hash():
            raise ValueError('Invalid collection evidence hash or duplicate field')
        return self


class CollectionEvidence(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal['1.0.0'] = '1.0.0'
    run_id: str
    observations: list[FieldObservation] = Field(max_length=1)
    workflow_complete: bool
    response_status: Literal[200] | None
    observation_ms: Literal[500] = 500
    failures: list[str]
    browser_version: str
    software_version: str = __version__


class CollectionFinding(BaseModel):
    model_config = ConfigDict(extra='forbid')
    verdict: Literal['contradicted', 'consistent_under_tested_conditions', 'inconclusive']
    unexpected_fields: list[str]
    evidence_ids: list[str]
    explanation: str


class CollectionVideo(BaseModel):
    name: Literal['submission'] = 'submission'
    sha256: str
    bytes: int


class CollectionResult(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal['1.0.0'] = '1.0.0'
    id: str
    completed_at: datetime
    fixture_mode: Literal['correct', 'fault']
    plan: CollectionPlan
    evidence: CollectionEvidence
    finding: CollectionFinding
    videos: list[CollectionVideo] = Field(default_factory=list)


def preview(analysis: PolicyAnalysis, candidate_id: str) -> CollectionPlan:
    original = next((c for c in analysis.commitments if c.id == candidate_id), None)
    review = next((r for r in reversed(analysis.reviews) if r.candidate_id == candidate_id), None)
    if original is None or review is None or review.decision == 'excluded':
        raise ValueError('Confirm or correct this statement before previewing; excluded statements cannot run.')
    c = review.interpretation
    if not (c.source_span.exact_text == STATEMENT and c.actor == 'we' and c.action == 'collect'
            and c.data_categories == ['email address'] and c.modality == 'declare'
            and c.condition is None and c.recipient is None and c.purpose in (None, 'send a receipt')
            and not c.exceptions and not c.temporal_constraints and not c.unresolved_references):
        raise ValueError('Only the exact reviewed email-only synthetic sample has a collection adapter. '
                         'A non-exclusive or differently scoped policy cannot be treated as email-only.')
    return CollectionPlan(source_analysis_id=analysis.id, source_policy=analysis.document,
                          original_candidate=original, review=review)


def assess(evidence: CollectionEvidence) -> CollectionFinding:
    evidence = CollectionEvidence.model_validate_json(evidence.model_dump_json())
    observation = evidence.observations[0] if len(evidence.observations) == 1 else None
    return assess_submission(
        observation.fields if observation else [],
        observation.id if observation else '',
        complete=not evidence.failures and evidence.workflow_complete and evidence.response_status == 200,
    )


def assess_submission(fields: Sequence[str], evidence_id: str, *, complete: bool) -> CollectionFinding:
    """Shared email-only decision. Each adapter checks its own transport and field schema."""
    if not complete or not evidence_id or 'email' not in fields or len(set(fields)) != len(fields):
        return CollectionFinding(verdict='inconclusive', unexpected_fields=[], evidence_ids=[],
                                 explanation='Submission, response or capture evidence is incomplete; no consistency conclusion is supported.')
    unexpected = sorted(set(fields) - {'email'})
    return CollectionFinding(verdict='contradicted' if unexpected else 'consistent_under_tested_conditions',
                             unexpected_fields=unexpected, evidence_ids=[evidence_id],
                             explanation=('The submitted JSON included fields outside the explicit email-only scope.'
                                          if unexpected else 'Only the email field was observed in this receipt submission.'))


@contextmanager
def fixture_server(mode: Literal['correct', 'fault']) -> Iterator[str]:
    if mode not in ('correct', 'fault'):
        raise ValueError('Unknown synthetic variant')
    body = files('privacyfidelity').joinpath('fixtures/collection.html').read_text().replace(
        '__FAULTY__', 'true' if mode == 'fault' else 'false').encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path != '/':
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            length = int(self.headers.get('Content-Length', '0'))
            if self.path != '/receipt' or not 0 < length <= 1024:
                self.send_error(400)
                return
            self.rfile.read(length)  # Synthetic request only; never persist values.
            self.send_response(200)
            self.send_header('Content-Length', '2')
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{}')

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


def execute(plan: CollectionPlan, mode: Literal['correct', 'fault'], video_root: Path | None = None) -> CollectionResult:
    if mode not in ('correct', 'fault'):
        raise ValueError('Unknown synthetic variant')
    run_id = str(uuid4())
    video_dir = video_root / run_id if video_root is not None else None
    if video_dir:
        video_dir.mkdir(parents=True, exist_ok=True)
    observations: list[FieldObservation] = []
    failures: list[str] = []
    version, complete = 'unavailable', False
    response_status: Literal[200] | None = None
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    try:
        with fixture_server(mode) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, chromium_sandbox=True)
            version = browser.version
            context = browser.new_context(service_workers='block', accept_downloads=False,
                                          viewport={'width':960, 'height':640}, record_video_dir=video_dir,
                                          record_video_size={'width':960, 'height':640} if video_dir else None)
            page = context.new_page()
            try:
                def gate(route: Route) -> None:
                    parsed = urlsplit(route.request.url)
                    if parsed.scheme + '://' + parsed.netloc != origin or parsed.query:
                        failures.append('Unexpected destination blocked; details suppressed.')
                        route.abort('blockedbyclient')
                    elif parsed.path == '/' and route.request.method == 'GET':
                        route.continue_()
                    elif parsed.path == '/receipt' and route.request.method == 'POST' and not observations:
                        data = route.request.post_data_json
                        if not isinstance(data, dict) or not set(data) <= {'email', 'device_id'}:
                            failures.append('Unexpected synthetic submission shape; payload suppressed.')
                            route.abort('blockedbyclient')
                            return
                        observation = FieldObservation.model_construct(
                            id=run_id+'-submission', event_time=datetime.now(UTC), fields=sorted(data), artifact_hash='0'*64)
                        observations.append(FieldObservation.model_validate({**observation.model_dump(), 'artifact_hash':observation.payload_hash()}))
                        route.continue_()
                    else:
                        failures.append('Unexpected fixture request blocked; details suppressed.')
                        route.abort('blockedbyclient')
                context.route('**/*', gate)
                context.route_web_socket('**/*', lambda ws: ws.close())
                page.set_default_timeout(3000)
                page.set_default_navigation_timeout(5000)
                page.goto(origin, wait_until='load')
                if video_dir:
                    _video_caption(page, 'Recording guide: enter synthetic email and submit the receipt form.')
                    page.wait_for_timeout(1200)
                page.locator('#email').fill('demo@example.test')
                if video_dir:
                    page.locator('#submit').evaluate("el => el.style.outline = '4px solid #df5728'")
                    page.wait_for_timeout(800)
                with page.expect_response(lambda response: response.url == origin+'/receipt' and response.request.method == 'POST') as received:
                    page.locator('#submit').click()
                if received.value.status == 200:
                    response_status = 200
                page.locator('#status').filter(has_text='Receipt request received').wait_for()
                page.wait_for_timeout(500)
                complete = True
                if video_dir:
                    _video_caption(page, 'Recording guide: submission completed. Field-name evidence is in the report.')
                    page.wait_for_timeout(2000)
            finally:
                context.close()
                if video_dir and page.video:
                    page.video.save_as(video_dir/'submission.webm')
                    page.video.delete()
                browser.close()
    except Exception:
        failures.append('Bounded synthetic collection execution failed; raw details suppressed.')
    evidence = CollectionEvidence(run_id=run_id, observations=observations, workflow_complete=complete,
                                  response_status=response_status, failures=failures, browser_version=version)
    videos = []
    if video_dir and (path := video_dir/'submission.webm').is_file():
        videos.append(CollectionVideo(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), bytes=path.stat().st_size))
    return CollectionResult(id=run_id, completed_at=datetime.now(UTC), fixture_mode=mode, plan=plan,
                            evidence=evidence, finding=assess(evidence), videos=videos)
