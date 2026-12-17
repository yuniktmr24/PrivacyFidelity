"""Second synthetic application: a workshop booking and a configurable receipt request."""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

# The studio owns the sample data. Only field names leave the loopback exercise.
SAMPLE = {
    "email": "guest@example.test",
    "device_id": "simulated-browser",
    "member_id": "simulated-membership",
}


def sample_fields(body: bytes) -> tuple[str, ...] | None:
    """Only accept exact UTF-8 JSON the synthetic shop can emit, including key order."""
    if not 0 < len(body) <= 1024:
        return None
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or "email" not in data or not data.keys() <= SAMPLE.keys():
        return None
    expected = {name: SAMPLE[name] for name in data}
    # Exact bytes also exclude duplicate keys, hidden values and arbitrary whitespace.
    if json.dumps(expected, separators=(",", ":")).encode() != body:
        return None
    return tuple(sorted(data))


@dataclass(frozen=True)
class Checkout:
    mapping: tuple[str, ...]
    available: bool = True
    acknowledge_fields: bool = True

    def __post_init__(self) -> None:
        if (
            "email" not in self.mapping
            or len(set(self.mapping)) != len(self.mapping)
            or not set(self.mapping) <= SAMPLE.keys()
        ):
            raise ValueError("Unsupported receipt mapping")

    def remove(self, names: set[str]) -> "Checkout":
        if not names or "email" in names or not names <= set(self.mapping):
            raise ValueError("Select existing optional fields")
        return replace(self, mapping=tuple(k for k in self.mapping if k not in names))


def attach_studio(
    app: FastAPI,
    lookup: Callable[[str, int], Checkout],
    witness: Callable[[str, int, str, list[str], int], None],
) -> None:
    page = Path(__file__).with_name("studio.html").read_text(encoding="utf-8")
    base = "/studio/{case}/{revision}/"

    @app.get(base)
    def studio(case: str, revision: int) -> HTMLResponse:
        lookup(case, revision)
        return HTMLResponse(page)

    @app.get(base + "mapping")
    def mapping(case: str, revision: int) -> tuple[str, ...]:
        return lookup(case, revision).mapping

    @app.post(base + "receipt")
    async def receive(case: str, revision: int, request: Request) -> JSONResponse:
        # Read the actual POST, without inferring received names from configuration.
        checkout = lookup(case, revision)
        body = await request.body()
        names = sample_fields(body)
        if names is None:
            raise HTTPException(400)
        status = 200 if checkout.available else 503
        if "x-review-run" in request.headers and checkout.acknowledge_fields:
            witness(case, revision, request.headers["x-review-run"], list(names), status)
        return JSONResponse(
            {"accepted": checkout.available},
            status_code=status,
            headers={
                "X-Receipt-Fields": ",".join(names),
                "X-Receipt-SHA256": hashlib.sha256(body).hexdigest(),
            }
            if checkout.acknowledge_fields
            else {},
        )
