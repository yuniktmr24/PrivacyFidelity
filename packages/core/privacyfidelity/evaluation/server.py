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


def create_app(session: Session | None, port: int | None = None, *, prefix: str = "") -> FastAPI:
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    lock = Lock()
    assets = Path(__file__).parent

    def local_port(request: Request) -> int:
        # A mounted app uses the listening socket, never a client-supplied Host or URL.
        if port is not None:
            return port
        address = request.scope.get("server")
        return address[1] if address and isinstance(address[1], int) else 0

    def current() -> Session:
        if session is None:
            raise HTTPException(409)
        return session

    @app.middleware("http")
    async def local_only(request: Request, call_next: RequestResponseEndpoint) -> Response:
        bound_port = local_port(request)
        headers = request.headers
        host = headers.get("host", "")
        allowed_hosts = {f"127.0.0.1:{bound_port}"}
        if prefix:
            allowed_hosts.add(f"localhost:{bound_port}")
        if (
            not bound_port
            or host not in allowed_hosts
            or headers.get("sec-fetch-site") == "cross-site"
        ):
            return Response(status_code=403)
        if request.method == "POST":
            if (
                headers.get("origin") != "http://" + host
                or headers.get("content-type") != "application/json"
            ):
                return Response(status_code=403)
            length = headers.get("content-length", "")
            # Only the mounted policy planner accepts a notice in its JSON request.
            limit = 32768 if prefix and request.url.path == prefix + "/full-policy/step" else 1024
            if (
                not length.isdecimal()
                or len(length) > len(str(limit))
                or int(length) > limit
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
        trial = current().trials.get(case)
        # No lock here. Playwright calls this server while an action holds the lock.
        if not trial or not trial.started or not 0 <= revision < len(trial.versions):
            raise HTTPException(404)
        return trial.versions[revision]

    def witness(case: str, revision: int, run: str, names: list[str], status: int) -> None:
        if not lock.acquire(blocking=False):
            raise HTTPException(409)
        try:
            session = current()
            if case not in session.trials:
                raise HTTPException(409)
            session.trials[case].witness(revision, run, names, status)
            session.persist()
        except ValueError:
            raise HTTPException(409) from None
        finally:
            lock.release()

    attach_studio(app, lookup, witness)

    if prefix:
        # Keep the reviewer-only CLI limited to the original blinded receipt cases.
        from .full_policy import create_review

        app.mount("/full-policy", create_review())

    @app.get("/")
    def home() -> Response:
        page = (assets / "review.html").read_text(encoding="utf-8")
        if prefix:
            page = page.replace(
                "<!-- workspace styles -->", '<link rel="stylesheet" href="/assets/workspace.css">'
            )
        return Response(page, media_type="text/html")

    @app.get("/assets/{name}")
    def asset(name: str) -> Response:
        if name not in {"studio.js", "review.js", "review.css", "network.js", "network.css"}:
            raise HTTPException(404)
        kind = "text/css" if name.endswith(".css") else "text/javascript"
        return Response((assets / name).read_bytes(), media_type=kind)

    @app.get("/review.json")
    def report(session_id: str | None = None) -> Response:
        nonlocal session
        with lock:
            if session_id is not None and session_id != current().id:
                raise HTTPException(409)
            # Policy-only use creates no sample files. All tabs share this one exercise.
            if session is None:
                try:
                    session = Session(Path("artifacts/evaluation"))
                except OSError:
                    raise HTTPException(503) from None
                print(f"Session folder (coordinator only): {session.directory}", flush=True)
            return Response(encode(session.report()), media_type="application/json")

    @app.post("/restart")
    def restart(request: Restart) -> JSONResponse:
        nonlocal session
        if not lock.acquire(blocking=False):
            raise HTTPException(409)
        try:
            # A stale tab or double click cannot replace a newer session.
            if session is None or request.session_id != session.id:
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
            trial = current().trials.get(case)
            capture = next((c for c in trial.captures if c.run_id == run), None) if trial else None
            if capture is None:
                raise HTTPException(404)
            trace = capture.trace
            if not trace:
                return JSONResponse({"available": False})
            return JSONResponse(
                {
                    "available": True,
                    "path": f"{prefix}/studio/{case}/{capture.revision}/receipt",
                    "body": trace.body.decode("utf-8"),
                    "receiverDigest": trace.receiver_digest,
                    "received": list(capture.received),
                    "status": capture.status,
                }
            )

    @app.post("/cases/{case}")
    def act(case: str, action: Action, request: Request) -> JSONResponse:
        if not lock.acquire(blocking=False):
            raise HTTPException(409)
        try:
            session = current()
            if case not in session.trials:
                raise HTTPException(404)
            try:
                session.trials[case].advance(action, local_port(request), prefix)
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
