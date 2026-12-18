"""Loopback-only, session-scoped policy analysis API and local Vue application."""
from __future__ import annotations

import html
import json
import secrets
import shutil
import tempfile
import threading
import time
from collections.abc import Awaitable, Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, AsyncIterator, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from pydantic import SecretStr
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.staticfiles import StaticFiles

from .agent_api import Runs
from .collection_demo import CollectionResult
from .collection_demo import execute as execute_collection
from .collection_demo import preview as preview_collection
from .consent_demo import DemoRequest, DemoResult
from .consent_demo import execute as execute_demo
from .consent_demo import preview as preview_demo
from .evaluation.server import create_app as create_evaluation
from .evaluation.session import Session as EvaluationSession
from .policy_contracts import (
    PolicyAnalysis,
    PolicyInput,
    ReviewEvent,
    ReviewRequest,
    validate_review,
)

WEB = Path(__file__).with_name("web")
MAX_BODY = 160_000
SESSION_TTL = 3600


@dataclass
class Job:
    id: str
    owner: str
    status: str = "queued"
    phase: str = "Waiting to start"
    error: str | None = None
    report_id: str | None = None
    report: PolicyAnalysis | None = None
    demo_results: list[DemoResult] = field(default_factory=list)
    collection_results: list[CollectionResult] = field(default_factory=list)

    def public(self) -> dict[str, str | None]:
        return {"id": self.id, "status": self.status, "phase": self.phase,
                "error": self.error, "report_id": self.report_id}


@dataclass
class Session:
    csrf: str
    created: float = field(default_factory=time.monotonic)


class Store:
    def __init__(self) -> None:
        self.video_directory = tempfile.TemporaryDirectory(prefix="privacyfidelity-videos-")
        self.video_root = Path(self.video_directory.name)
        self.sessions: dict[str, Session] = {}
        self.jobs: dict[str, Job] = {}
        self.lock = threading.RLock()
        self.slots = threading.BoundedSemaphore(4)
        self.demo_slot = threading.BoundedSemaphore(1)
        self.agent_runs = Runs()
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="policy-scan")

    def purge(self) -> None:
        with self.lock:
            expired = {sid for sid, value in self.sessions.items()
                       if time.monotonic() - value.created > SESSION_TTL}
            for sid in expired:
                del self.sessions[sid]
            if expired:
                self.agent_runs.purge(set(self.sessions))
            for jid, job in self.jobs.items():
                if job.owner in expired:
                    shutil.rmtree(self.video_root / jid, ignore_errors=True)
            self.jobs = {jid: job for jid, job in self.jobs.items() if job.owner not in expired}

    def execute(self, job: Job, payload: PolicyInput, once: SecretStr | None = None) -> None:
        from .policy_fetch import PolicyFetchError, fetch_policy
        from .policy_model import ModelError, analyze_with_model
        from .policy_openai import analyze_with_openai
        from .policy_rules import analyze_policy, snapshot_from_text

        try:
            with self.lock:
                job.status = "running"
                job.phase = "Retrieving policy" if payload.url else "Preparing policy text"
            document = (fetch_policy(payload.url, payload.direct_policy) if payload.url
                        else snapshot_from_text(payload.text or ""))
            with self.lock:
                job.phase = ("Extracting with local Qwen3 (up to 3 minutes)"
                             if payload.provider == "ollama" else "Extracting with OpenAI"
                             if payload.provider == "openai" else "Extracting candidate commitments")
            if payload.provider == "openai":
                report = analyze_with_openai(document, payload.openai_model,
                                             allow_external=payload.allow_external, once=once)
            else:
                report = (analyze_with_model(document) if payload.provider == "ollama"
                          else analyze_policy(document))
            report = PolicyAnalysis.model_validate_json(report.model_dump_json())
            with self.lock:
                if self.jobs.get(job.id) is job:
                    job.report = report
                    job.report_id = job.id
                    job.status = "completed"
                    job.phase = "Ready for review"
        except (PolicyFetchError, ModelError) as exc:
            with self.lock:
                job.error = str(exc)
                job.status = "failed"
                job.phase = "Unable to complete policy analysis"
        except Exception:
            with self.lock:
                job.error = "Unable to analyze this input. Try a shorter English policy or paste its text."
                job.status = "failed"
                job.phase = "Analysis failed"
        finally:
            self.slots.release()


def export_html(report: PolicyAnalysis) -> str:
    report = PolicyAnalysis.model_validate_json(report.model_dump_json())
    esc = html.escape
    provider = (("OpenAI" if report.model_run.provider == "openai" else "Local Ollama")
                + f" · {report.model_run.model}" if report.model_run else "rules baseline")
    model_details = ("<h2>Model provenance</h2><pre>" + esc(report.model_run.model_dump_json(indent=2))
                     + "</pre>" if report.model_run else "")
    cards = "".join(
        f"<section><h2>Extracted policy statement · {esc(c.action or 'Unresolved action')}</h2>"
        f"<p>Behavior not tested · Original interpretation: {esc(c.modality)}</p>"
        f"<blockquote>{esc(c.source_span.exact_text)}</blockquote>"
        f"<p>Source characters {c.source_span.start}–{c.source_span.end}. "
        f"Observability: {esc(c.observability)}.</p><p>{esc(c.rationale)}</p>"
        f"<details><summary>Full original extraction</summary><pre>{esc(c.model_dump_json(indent=2))}</pre></details></section>"
        for c in report.commitments
    )
    review_details = "<h2>Human review history</h2><p>Local reviewer attestations; identity and independence " \
        "are not verified. Reviews do not establish behavior or compliance. Original extractions above are preserved.</p>"
    for event in report.reviews:
        review_details += (f"<section><h3>{esc(event.candidate_id)} · revision {event.revision} · "
                           f"{esc(event.decision)}</h3><pre>{esc(event.model_dump_json(indent=2))}</pre></section>")
    if not report.reviews:
        review_details += "<p>No human reviews recorded.</p>"
    notes = "".join(f"<li>{esc(v)}</li>" for v in report.review_notes + report.limitations)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>PrivacyFidelity policy analysis</title>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<style>body{{font:16px/1.6 system-ui;max-width:960px;margin:3rem auto;padding:0 1.5rem;color:#163238}}section{{border-top:1px solid #cbd5d8;padding:1rem 0}}blockquote{{border-left:4px solid #16796f;margin:1rem 0;padding:1rem;background:#eef7f5}}pre{{white-space:pre-wrap;overflow-wrap:anywhere}}</style>
<h1>PrivacyFidelity</h1><p>Policy analysis only · {esc(provider)} · Behavior not tested · interpretation reviews recorded separately</p>
<p>{esc(report.document.title)} · {esc(report.document.final_url or 'Pasted policy')}</p>
<p>Retrieved: {esc(report.document.fetched_at.isoformat())}</p>
<p>Snapshot SHA-256: {esc(report.document.sha256)}</p>{cards}{review_details}{model_details}
<h2>Review notes and limitations</h2><ul>{notes}</ul>
<h2>Source snapshot</h2><pre>{esc(report.document.normalized_text)}</pre></html>"""


def create_app(*, testing: bool = False, evaluation_session: EvaluationSession | None = None,
               session_cookie: str = "pf_session") -> FastAPI:
    store = Store()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        store.agent_runs.purge(set())
        store.pool.shutdown(wait=True, cancel_futures=True)
        store.jobs.clear()
        store.sessions.clear()
        store.video_directory.cleanup()

    app = FastAPI(title="PrivacyFidelity local policy analysis", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store
    app.add_middleware(TrustedHostMiddleware,
                       allowed_hosts=["127.0.0.1", "localhost"] + (["testserver"] if testing else []))

    @app.middleware("http")
    async def local_boundary(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        if (request.headers.get("sec-fetch-site") == "cross-site"
                or request.headers.get("origin") not in (None, "http://" + request.headers.get("host", ""))):
            return JSONResponse({"detail": "Cross-origin requests are disabled."}, status_code=403)
        response = await call_next(request)
        response.headers.update({
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
        })
        # Preserve the sample's stricter policy, including its ban on form submissions.
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'self'",
        )
        return response

    def identity(request: Request, *, mutation: bool = False) -> str:
        store.purge()
        sid = request.cookies.get(session_cookie, "")
        with store.lock:
            session = store.sessions.get(sid)
            if session is None:
                raise HTTPException(401, "Session expired. Refresh the page and try again.")
            if mutation and not secrets.compare_digest(request.headers.get("x-pf-csrf", ""), session.csrf):
                raise HTTPException(403, "Invalid request token. Refresh the page.")
        return sid

    def owned(request: Request, jid: str) -> Job:
        sid = identity(request)
        with store.lock:
            job = store.jobs.get(jid)
            if job is None or job.owner != sid:
                raise HTTPException(404, "Job not found or expired.")
            return job

    @app.get("/v1/providers")
    def providers() -> dict[str, object]:
        from .policy_model import model_status
        from .policy_openai import status as openai_status

        return {"rules": {"available": True, "model": None, "detail": "Offline rules baseline"},
                "ollama": model_status(), "openai": openai_status()}

    @app.get("/v1/session")
    def session(request: Request, response: Response) -> dict[str, str]:
        store.purge()
        sid = request.cookies.get(session_cookie, "")
        with store.lock:
            if sid not in store.sessions:
                if len(store.sessions) >= 32:
                    raise HTTPException(429, "Local session capacity reached. Restart to clear sessions.")
                sid = secrets.token_urlsafe(32)
                store.sessions[sid] = Session(csrf=secrets.token_urlsafe(32))
            token = store.sessions[sid].csrf
        response.set_cookie(session_cookie, sid, httponly=True, samesite="strict", max_age=SESSION_TTL)
        return {"csrf_token": token, "provider": "rules-baseline-v1"}

    @app.post("/v1/policy-scans", status_code=202)
    async def scan(request: Request) -> dict[str, str | None]:
        sid = identity(request, mutation=True)
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            raise HTTPException(415, "Send policy input as JSON.")
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > MAX_BODY:
                raise HTTPException(413, "Input exceeds 160 KB. Use a shorter policy.")
        try:
            data = json.loads(body)
            if not isinstance(data, dict):
                raise ValueError()
            supplied = "openai_key" in data
            raw = data.pop("openai_key", None)
            payload = PolicyInput.model_validate(data)
        except (ValueError, TypeError):
            raise HTTPException(422, "Provide either a URL or nonempty policy text, up to 100,000 characters.") from None
        if payload.provider == "openai" and not payload.allow_external:
            raise HTTPException(422, "Confirm sending this policy to OpenAI and incurring API usage charges.")
        once = None
        if supplied:
            from .openai_config import one_run_key
            if (payload.provider != "openai" or not request.client
                    or request.client.host not in {"127.0.0.1", "::1"}
                    or request.headers.get("origin") != "http://" + request.headers.get("host", "")):
                raise HTTPException(403, "One-time keys require the local OpenAI workspace.")
            try:
                once = one_run_key(raw)
            except ValueError:
                raise HTTPException(422, "Enter a valid OpenAI project API key.") from None
            if once.get_secret_value() in (payload.url or payload.text or ""):
                raise HTTPException(422, "Remove the API key from the source before analyzing.")
        with store.lock:
            if len(store.jobs) >= 32 or sum(j.owner == sid for j in store.jobs.values()) >= 8:
                raise HTTPException(429, "Delete a prior analysis before starting another.")
            if not store.slots.acquire(blocking=False):
                raise HTTPException(429, "Local workers are busy. Try again shortly.")
            job = Job(id=str(uuid4()), owner=sid)
            store.jobs[job.id] = job
            store.pool.submit(store.execute, job, payload, once)
            return job.public()

    @app.get("/v1/jobs/{jid}")
    def job_status(jid: str, request: Request) -> dict[str, str | None]:
        job = owned(request, jid)
        with store.lock:
            return job.public()

    @app.delete("/v1/jobs/{jid}", status_code=204)
    def delete_job(jid: str, request: Request) -> Response:
        identity(request, mutation=True)
        job = owned(request, jid)
        with store.lock:
            store.jobs.pop(job.id, None)
            shutil.rmtree(store.video_root / job.id, ignore_errors=True)
        return Response(status_code=204)

    def ready(request: Request, jid: str) -> PolicyAnalysis:
        job = owned(request, jid)
        with store.lock:
            if job.report is None:
                raise HTTPException(409, "Analysis is not ready.")
            return job.report

    @app.get("/v1/reports/{jid}")
    def report(jid: str, request: Request) -> PolicyAnalysis:
        return ready(request, jid)

    @app.post("/v1/reports/{jid}/reviews")
    async def review(jid: str, request: Request) -> PolicyAnalysis:
        identity(request, mutation=True)
        job = owned(request, jid)
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            raise HTTPException(415, "Send review input as JSON.")
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > MAX_BODY:
                raise HTTPException(413, "Review exceeds 160 KB.")
        try:
            payload = ReviewRequest.model_validate(json.loads(body))
        except (ValueError, TypeError):
            raise HTTPException(422, "Provide a bounded interpretation, reviewer name and review rationale.") from None
        with store.lock:
            # Recheck ownership/liveness after awaiting body reads.
            job = owned(request, jid)
            if job.report is None:
                raise HTTPException(409, "Analysis is not ready.")
            result = job.report
            if len(result.reviews) >= 200:
                raise HTTPException(429, "Review history limit reached. Export this run.")
            original = next((c for c in result.commitments if c.id == payload.candidate_id), None)
            if original is None:
                raise HTTPException(404, "Statement not found.")
            previous = next((e for e in reversed(result.reviews) if e.candidate_id == payload.candidate_id), None)
            revision = previous.revision if previous else 0
            if payload.expected_revision != revision:
                raise HTTPException(409, "This statement has a newer review. Reload the report before saving.")
            try:
                validate_review(original, previous.interpretation if previous else original,
                                payload.interpretation, payload.decision)
                event = ReviewEvent(candidate_id=original.id, revision=revision + 1,
                                    reviewed_at=datetime.now(UTC), reviewer=payload.reviewer.strip(),
                                    note=payload.note.strip(), decision=payload.decision,
                                    interpretation=payload.interpretation)
                updated = result.model_dump()
                updated["reviews"] = [*result.reviews, event]
                validated = PolicyAnalysis.model_validate(updated)
            except ValueError:
                raise HTTPException(422, "Preserve the source evidence; use corrected for edits or confirmed/excluded without edits.") from None
            job.report = validated
            return validated

    @app.get("/v1/reports/{jid}/export")
    def download(jid: str, request: Request, format: Literal["json", "html"] = "json") -> Response:
        result = ready(request, jid)
        headers = {"Content-Disposition": f'attachment; filename="privacyfidelity-policy.{format}"'}
        if format == "html":
            return HTMLResponse(export_html(result), headers=headers)
        return Response(result.model_dump_json(indent=2), media_type="application/json", headers=headers)

    @app.get("/v1/reports/{jid}/candidates/{cid}/test-plan")
    def test_plan(jid: str, cid: str, request: Request, download: bool = False) -> Response:
        from .test_planning import plan_statement

        with store.lock:
            try:
                plan = plan_statement(ready(request, jid), cid)
            except ValueError as exc:
                raise HTTPException(404, str(exc)) from None
            headers = ({"Content-Disposition": 'attachment; filename="privacyfidelity-test-plan.json"'}
                       if download else {})
            return Response(plan.model_dump_json(indent=2), media_type="application/json", headers=headers)

    @app.get("/v1/reports/{jid}/candidates/{cid}/consent-preview")
    def consent_preview(jid: str, cid: str, request: Request) -> object:
        with store.lock:
            try:
                return preview_demo(ready(request, jid), cid)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from None

    @app.post("/v1/reports/{jid}/candidates/{cid}/consent-demo")
    async def consent_run(jid: str, cid: str, request: Request) -> DemoResult:
        identity(request, mutation=True)
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 2048:
                raise HTTPException(413, "Demo request exceeds 2 KB.")
        try:
            payload = DemoRequest.model_validate_json(body)
        except ValueError:
            raise HTTPException(422, "Provide the review revision, fixture variant and synthetic-only acknowledgement.") from None
        with store.lock:
            job = owned(request, jid)
            try:
                plan = preview_demo(ready(request, jid), cid)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from None
            if plan.review.revision != payload.expected_revision:
                raise HTTPException(409, "Review changed. Preview the current revision before running.")
            previous = [r for r in job.demo_results if r.plan.review.candidate_id == cid]
            if len(job.demo_results) - len(previous) >= 4:
                raise HTTPException(429, "Results for four statements are retained. Start a new analysis.")
            if not store.demo_slot.acquire(blocking=False):
                raise HTTPException(429, "A synthetic browser run is already active. Try again shortly.")
            for old in previous:
                shutil.rmtree(store.video_root / job.id / old.id, ignore_errors=True)
            job.demo_results = [r for r in job.demo_results if r.plan.review.candidate_id != cid]
        try:
            result = await run_in_threadpool(execute_demo, plan, payload.fixture_mode, store.video_root / job.id)
            with store.lock:
                # Never restore a deleted or expired report when the browser returns.
                current = owned(request, jid)
                if current is not job:
                    raise HTTPException(404, "Analysis expired during the run.")
                job.demo_results.append(result)
            return result
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(500, "Synthetic run could not complete. Check the local Chromium installation.") from None
        finally:
            with store.lock:
                if store.jobs.get(job.id) is not job:
                    shutil.rmtree(store.video_root / job.id, ignore_errors=True)
            store.demo_slot.release()

    @app.get("/v1/reports/{jid}/consent-results")
    def consent_results(jid: str, request: Request) -> list[DemoResult]:
        with store.lock:
            return list(owned(request, jid).demo_results)

    @app.get("/v1/reports/{jid}/consent-results/{rid}/videos/{arm}")
    def consent_video(jid: str, rid: str, arm: Literal["no_action", "reject", "accept"],
                      request: Request) -> Response:
        with store.lock:
            result = next((r for r in owned(request, jid).demo_results if r.id == rid), None)
            if result is None or not any(v.arm == arm for v in result.videos):
                raise HTTPException(404, "Video not found or expired.")
            path = store.video_root / jid / result.id / f"{arm}.webm"
            if not path.is_file():
                raise HTTPException(404, "Video not found or expired.")
            return FileResponse(path, media_type="video/webm")

    @app.get("/v1/reports/{jid}/consent-results/{rid}/export")
    def consent_export(jid: str, rid: str, request: Request) -> Response:
        with store.lock:
            result = next((r for r in owned(request, jid).demo_results if r.id == rid), None)
            if result is None:
                raise HTTPException(404, "Synthetic result not found or expired.")
            return Response(result.model_dump_json(indent=2), media_type="application/json",
                            headers={"Content-Disposition": 'attachment; filename="privacyfidelity-synthetic-evidence.json"'})

    @app.get("/v1/reports/{jid}/candidates/{cid}/collection-preview")
    def collection_preview(jid: str, cid: str, request: Request) -> object:
        with store.lock:
            try:
                return preview_collection(ready(request, jid), cid)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from None

    @app.post("/v1/reports/{jid}/candidates/{cid}/collection-demo")
    async def collection_run(jid: str, cid: str, request: Request) -> CollectionResult:
        identity(request, mutation=True)
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 2048:
                raise HTTPException(413, "Demo request exceeds 2 KB.")
        try:
            payload = DemoRequest.model_validate_json(body)
        except ValueError:
            raise HTTPException(422, "Provide the review revision, fixture variant and synthetic-only acknowledgement.") from None
        with store.lock:
            job = owned(request, jid)
            try:
                plan = preview_collection(ready(request, jid), cid)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from None
            if plan.review.revision != payload.expected_revision:
                raise HTTPException(409, "Review changed. Preview the current revision before running.")
            previous = [r for r in job.collection_results if r.plan.review.candidate_id == cid]
            if len(job.collection_results) - len(previous) >= 4:
                raise HTTPException(429, "Results for four statements are retained. Start a new analysis.")
            if not store.demo_slot.acquire(blocking=False):
                raise HTTPException(429, "A synthetic browser run is already active. Try again shortly.")
            for old in previous:
                shutil.rmtree(store.video_root / job.id / old.id, ignore_errors=True)
            job.collection_results = [r for r in job.collection_results if r.plan.review.candidate_id != cid]
        try:
            result = await run_in_threadpool(execute_collection, plan, payload.fixture_mode, store.video_root / job.id)
            with store.lock:
                # Never restore a deleted or expired report when the browser returns.
                current = owned(request, jid)
                if current is not job:
                    raise HTTPException(404, "Analysis expired during the run.")
                job.collection_results.append(result)
            return result
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(500, "Synthetic run could not complete. Check the local Chromium installation.") from None
        finally:
            with store.lock:
                if store.jobs.get(job.id) is not job:
                    shutil.rmtree(store.video_root / job.id, ignore_errors=True)
            store.demo_slot.release()

    @app.get("/v1/reports/{jid}/collection-results")
    def collection_results(jid: str, request: Request) -> list[CollectionResult]:
        with store.lock:
            return list(owned(request, jid).collection_results)

    @app.get("/v1/reports/{jid}/collection-results/{rid}/videos/{arm}")
    def collection_video(jid: str, rid: str, arm: Literal["submission"],
                      request: Request) -> Response:
        with store.lock:
            result = next((r for r in owned(request, jid).collection_results if r.id == rid), None)
            if result is None or not any(v.name == arm for v in result.videos):
                raise HTTPException(404, "Video not found or expired.")
            path = store.video_root / jid / result.id / f"{arm}.webm"
            if not path.is_file():
                raise HTTPException(404, "Video not found or expired.")
            return FileResponse(path, media_type="video/webm")

    @app.get("/v1/reports/{jid}/collection-results/{rid}/export")
    def collection_export(jid: str, rid: str, request: Request) -> Response:
        with store.lock:
            result = next((r for r in owned(request, jid).collection_results if r.id == rid), None)
            if result is None:
                raise HTTPException(404, "Synthetic result not found or expired.")
            return Response(result.model_dump_json(indent=2), media_type="application/json",
                            headers={"Content-Disposition": 'attachment; filename="privacyfidelity-collection-evidence.json"'})

    @app.post("/v1/lab/check/{kind}/{mode}")
    def lab_check(request: Request, kind: Literal["consent", "gpc"],
                  mode: Literal["fault", "correct"]) -> dict[str, Any]:
        from .lab import run_check

        identity(request, mutation=True)
        if not store.demo_slot.acquire(blocking=False):
            raise HTTPException(409, "A local browser test is running. Try again shortly.")
        try:
            return run_check(kind, mode)
        finally:
            store.demo_slot.release()

    @app.post("/v1/lab/desktop-replay")
    async def desktop_replay(request: Request) -> dict[str, Any]:
        from .desktop import Bundle, summarize

        identity(request, mutation=True)
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > MAX_BODY:
                raise HTTPException(413, "Choose a desktop bundle smaller than 160 KB.")
            data.extend(chunk)
        try:
            bundle = Bundle.model_validate_json(bytes(data))
            if "protocol" not in bundle.model_fields_set:
                raise ValueError
            return {"protocol": bundle.protocol, "summary": summarize(bundle)}
        except (ValueError, RecursionError):
            raise HTTPException(422, "Choose a complete PrivacyFidelity desktop bundle.") from None

    @app.post("/v1/runtime-scans")
    def runtime_disabled(request: Request) -> None:
        identity(request, mutation=True)
        raise HTTPException(403, "Public behavioral scanning is not enabled in this local policy interface.")

    store.agent_runs.attach(app, identity, store.pool)

    sample_path = "/samples/evaluation"
    app.mount(sample_path, create_evaluation(evaluation_session, prefix=sample_path), name="evaluation")

    web = WEB
    if (web / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=web / "assets"), name="assets")

    @app.get("/")
    def index() -> Response:
        if not (web / "index.html").is_file():
            return HTMLResponse("<h1>PrivacyFidelity</h1><p>Build apps/web first; see README.</p>", status_code=503)
        return FileResponse(web / "index.html")

    return app


def serve(port: int = 8766) -> None:
    import uvicorn

    # Cookies are shared between ports. Leave the original workspace session intact.
    cookie = "pf_session" if port == 8766 else f"pf_session_{port}"
    uvicorn.run(create_app(session_cookie=cookie), host="127.0.0.1", port=port, access_log=False, proxy_headers=False,
                log_level="warning")
