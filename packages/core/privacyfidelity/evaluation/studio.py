"""Second synthetic application: a workshop booking and a configurable receipt request."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

# The studio owns the sample data. Only field names leave the loopback exercise.
SAMPLE = {
    "email": "guest@example.test",
    "device_id": "simulated-browser",
    "member_id": "simulated-membership",
}


@dataclass(frozen=True)
class Checkout:
    mapping: tuple[str, ...]
    available: bool = True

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
        return Checkout(tuple(k for k in self.mapping if k not in names), self.available)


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
        try:
            data = json.loads(await request.body())
        except (UnicodeError, ValueError):
            raise HTTPException(400) from None
        if (
            not isinstance(data, dict)
            or "email" not in data
            or any(k not in SAMPLE or v != SAMPLE[k] for k, v in data.items())
        ):
            raise HTTPException(400)
        status = 200 if checkout.available else 503
        if "x-review-run" in request.headers:
            witness(case, revision, request.headers["x-review-run"], sorted(data), status)
        return JSONResponse(
            {"accepted": checkout.available},
            status_code=status,
            headers={"X-Receipt-Fields": ",".join(sorted(data))},
        )
