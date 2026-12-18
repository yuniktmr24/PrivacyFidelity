"""In-memory browser runs with the policy workspace's session and CSRF boundary."""

import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass, field
from threading import Event, Lock
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from . import browser_agent as agent
from .agent_site import Site, SiteError, address, origins


class Trial(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=False)
    html: str | None = Field(default=None, min_length=1, max_length=100000)
    url: str | None = Field(default=None, min_length=1, max_length=500)
    policy: str = Field(min_length=1, max_length=12000)
    adaptive: bool = False
    authorized: Literal["owned-synthetic"]


@dataclass
class Run:
    owner: str
    stop: Event = field(default_factory=Event)
    status: str = "running"
    evidence: list[agent.Row] = field(default_factory=list)
    report: agent.Row = field(
        default_factory=lambda: dict(phase="Waiting for the local browser", steps=[])
    )


class Runs:
    def __init__(self) -> None:
        self.lock = Lock()
        self.jobs: dict[str, Run] = {}

    def purge(self, owners: set[str]) -> None:
        with self.lock:
            for key, job in list(self.jobs.items()):
                if job.owner not in owners:
                    job.stop.set()
                    del self.jobs[key]

    def execute(self, job: Run, trial: Trial) -> None:
        def publish(row: agent.Row) -> None:
            with self.lock:
                job.report = deepcopy(row)

        def remember(row: agent.Row) -> None:
            with self.lock:
                job.evidence.append(row)

        try:
            if trial.url:
                publish(dict(phase="Reading the local app and policy", steps=[]))
                site = Site.load(trial.url, trial.policy)
                final = agent.run(
                    site.html,
                    site.policy,
                    publish,
                    job.stop,
                    site=site,
                    evidence=remember,
                    adaptive=trial.adaptive,
                )
            else:
                assert trial.html is not None
                final = agent.run(
                    trial.html,
                    trial.policy,
                    publish,
                    job.stop,
                    evidence=remember,
                    adaptive=trial.adaptive,
                )
        except SiteError as exc:
            final = dict(job.report, phase="Finished", outcome="inconclusive", reason=str(exc))
        except Exception:
            final = dict(
                job.report,
                phase="Finished",
                outcome="inconclusive",
                reason="The local worker could not complete the experiment.",
            )
        with self.lock:
            job.report = final
            job.status = "finished"

    def attach(self, app: FastAPI, identity: Callable[..., str], pool: ThreadPoolExecutor) -> None:
        @app.get("/v1/browser-agent-config")
        def config() -> agent.Row:
            policy = os.getenv("PF_AGENT_EXAMPLE_POLICY", "")
            try:
                origin, _ = address(policy)
            except SiteError:
                origin = policy = ""
            return dict(origins=origins(), example=origin + "/" if origin else "", policy=policy)

        @app.post("/v1/browser-agent", status_code=202)
        async def launch(request: Request) -> dict[str, str]:
            sid = identity(request, mutation=True)
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                raise HTTPException(415, "Send JSON.")
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 160000:
                    raise HTTPException(413, "Use a smaller HTML file.")
            try:
                trial = Trial.model_validate_json(body)
                if bool(trial.url) == bool(trial.html) or not trial.policy.strip():
                    raise ValueError
                if trial.url:
                    origin, _ = address(trial.url)
                    if "://" in trial.policy.strip().split()[0]:
                        address(trial.policy.strip(), origin)
                elif (
                    not trial.html
                    or not trial.html.strip()
                    or len(trial.html.encode()) > 100000
                    or len(trial.policy) > 1000
                ):
                    raise ValueError
            except SiteError as exc:
                raise HTTPException(422, str(exc)) from None
            except ValueError:
                raise HTTPException(
                    422, "Confirm the authorized target and provide one valid app and policy."
                ) from None
            with self.lock:
                if any(job.status == "running" for job in self.jobs.values()):
                    raise HTTPException(
                        409, "A browser experiment is already running. Wait for it to finish."
                    )
                prior = [key for key, value in self.jobs.items() if value.owner == sid]
                for old in prior[:-3]:
                    del self.jobs[old]
                key = uuid4().hex
                job = Run(sid)
                self.jobs[key] = job
                pool.submit(self.execute, job, trial)
                return {"id": key}

        def owned(key: str, sid: str) -> Run:
            job = self.jobs.get(key)
            if not job or job.owner != sid:
                raise HTTPException(404, "Run unavailable. The workspace may have expired.")
            return job

        @app.get("/v1/browser-agent/{key}")
        def progress(key: str, request: Request) -> agent.Row:
            sid = identity(request)
            with self.lock:
                job = owned(key, sid)
                return dict(id=key, status=job.status, report=job.report)

        @app.get("/v1/browser-agent/{key}/evidence")
        def storage(key: str, request: Request) -> list[agent.Row]:
            sid = identity(request)
            with self.lock:
                return list(owned(key, sid).evidence)

        @app.post("/v1/browser-agent/{key}/stop")
        def stop(key: str, request: Request) -> dict[str, bool]:
            sid = identity(request, mutation=True)
            with self.lock:
                owned(key, sid).stop.set()
            return {"requested": True}
