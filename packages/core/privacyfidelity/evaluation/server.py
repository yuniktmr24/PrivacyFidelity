"""One local coordinator per session. Only the reviewer projection is served."""

from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.base import RequestResponseEndpoint

from .session import Action, Session, encode
from .studio import Checkout, attach_studio


class Restart(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    session_id: str = Field(pattern="^[a-f0-9]{32}$")
    confirm: Literal["restart"]


def create_app(session: Session, port: int) -> FastAPI:
    host = f"127.0.0.1:{port}"
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    lock = Lock()
    assets = Path(__file__).parent

    @app.middleware("http")
    async def local_only(request: Request, call_next: RequestResponseEndpoint) -> Response:
        headers = request.headers
        if headers.get("host") != host or headers.get("sec-fetch-site") == "cross-site":
            return Response(status_code=403)
        if request.method == "POST":
            if (
                headers.get("origin") != "http://" + host
                or headers.get("content-type") != "application/json"
            ):
                return Response(status_code=403)
            length = headers.get("content-length", "")
            if (
                not length.isdecimal()
                or len(length) > 4
                or int(length) > 1024
                or "transfer-encoding" in headers
            ):
                return Response(status_code=413)
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'; script-src 'self'; "
                "style-src 'self' 'unsafe-inline'; connect-src 'self'; base-uri 'none'; "
                "frame-ancestors 'none'; form-action 'none'",
            }
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> Response:
        return Response(status_code=422)

    def lookup(case: str, revision: int) -> Checkout:
        trial = session.trials.get(case)
        # No lock here. Playwright calls this server while an action holds the lock.
        if not trial or not trial.started or not 0 <= revision < len(trial.versions):
            raise HTTPException(404)
        return trial.versions[revision]

    def witness(case: str, revision: int, run: str, names: list[str], status: int) -> None:
        if not lock.acquire(blocking=False):
            raise HTTPException(409)
        try:
            if case not in session.trials:
                raise HTTPException(409)
            session.trials[case].witness(revision, run, names, status)
            session.persist()
        except ValueError:
            raise HTTPException(409) from None
        finally:
            lock.release()

    attach_studio(app, lookup, witness)

    @app.get("/")
    def home() -> Response:
        return Response((assets / "review.html").read_bytes(), media_type="text/html")

    @app.get("/assets/{name}")
    def asset(name: str) -> Response:
        if name not in {"studio.js", "review.js", "review.css", "network.js", "network.css"}:
            raise HTTPException(404)
        kind = "text/css" if name.endswith(".css") else "text/javascript"
        return Response((assets / name).read_bytes(), media_type=kind)

    @app.get("/review.json")
    def report(session_id: str | None = None) -> Response:
        with lock:
            if session_id is not None and session_id != session.id:
                raise HTTPException(409)
            return Response(encode(session.report()), media_type="application/json")

    @app.post("/restart")
    def restart(request: Restart) -> JSONResponse:
        nonlocal session
        if not lock.acquire(blocking=False):
            raise HTTPException(409)
        try:
            # A stale tab or double click cannot replace a newer session.
            if request.session_id != session.id:
                raise HTTPException(409)
            # Leave the old directory intact. Switch only after the new files exist.
            fresh = Session(session.directory.parent, scripted=session.mode == "scripted_test")
            result = JSONResponse(fresh.report())
            session = fresh
            print(f"Session folder (coordinator only): {session.directory}", flush=True)
            return result
        except OSError:
            raise HTTPException(503) from None
        finally:
            lock.release()

    @app.get("/network/{case}/{run}")
    def network(case: str, run: str) -> JSONResponse:
        # Run-scoped, read-only projection. No source mappings, assignments or verdicts.
        with lock:
            trial = session.trials.get(case)
            capture = next((c for c in trial.captures if c.run_id == run), None) if trial else None
            if capture is None:
                raise HTTPException(404)
            trace = capture.trace
            if not trace:
                return JSONResponse({"available": False})
            return JSONResponse(
                {
                    "available": True,
                    "path": f"/studio/{case}/{capture.revision}/receipt",
                    "body": trace.body.decode("utf-8"),
                    "receiverDigest": trace.receiver_digest,
                    "received": list(capture.received),
                    "status": capture.status,
                }
            )

    @app.post("/cases/{case}")
    def act(case: str, action: Action) -> JSONResponse:
        if not lock.acquire(blocking=False):
            raise HTTPException(409)
        try:
            if case not in session.trials:
                raise HTTPException(404)
            try:
                session.trials[case].advance(action, port)
            except ValueError:
                raise HTTPException(409) from None
            session.persist()
            return JSONResponse(session.report())
        finally:
            lock.release()

    return app


def serve(port: int, output: Path) -> None:
    import uvicorn

    if not 1024 <= port <= 65535:
        raise ValueError("Invalid local port")
    session = Session(output)
    print(f"Open http://127.0.0.1:{port} · Keep this terminal running.", flush=True)
    print(f"Session folder (coordinator only): {session.directory}", flush=True)
    uvicorn.run(
        create_app(session, port),
        host="127.0.0.1",
        port=port,
        access_log=False,
        proxy_headers=False,
        log_level="warning",
    )
