"""Exact synthetic field comparisons. No raw request data belongs in the evidence."""

from __future__ import annotations

import json
import re
from itertools import product
from typing import Literal
from urllib.parse import parse_qsl

from pydantic import BaseModel, ConfigDict

from .gpc_measurement import ROLES, Role, schedule

Encoding = Literal["query", "form", "json"]
ENCODINGS: tuple[Encoding, ...] = ("query", "form", "json")
Case = Literal["omit_both", "retain_id", "retain_both", "decoy", "missing_header"]
CASES: tuple[Case, ...] = ("omit_both", "retain_id", "retain_both", "decoy", "missing_header")
Verdict = Literal["neither", "id_only", "email_only", "both", "no_control", "inconclusive"]
SEED = 20261216


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Fields(Record):
    visitor_id: bool
    email: bool


def detect(encoding: Encoding, payload: bytes, visitor_id: str, email: str) -> Fields | None:
    """Accept only the controlled wire formats. Unknown is distinct from empty."""
    if not payload or len(payload) > 4096 or not visitor_id or not email or visitor_id == email:
        return None
    try:
        text = payload.decode("utf-8")
        if encoding == "json":
            # Preserve duplicate keys for inspection instead of taking just the last value.
            obj = json.loads(text, object_pairs_hook=lambda pairs: [v for _, v in pairs])
            if not isinstance(obj, list):
                return None
            values: list[str] = []
            stack = [(obj, 1)]
            while stack:
                item, depth = stack.pop()
                if isinstance(item, list):
                    if depth > 16:
                        return None
                    stack.extend((value, depth + 1) for value in item)
                elif isinstance(item, str):
                    values.append(item)
        elif encoding in ("query", "form"):
            if re.search(r"%(?![a-fA-F0-9]{2})", text):
                return None
            pairs = parse_qsl(
                text,
                keep_blank_values=True,
                strict_parsing=True,
                errors="strict",
                max_num_fields=24,
            )
            if not pairs:
                return None
            values = [v for _, v in pairs]
        else:
            return None
    except (ValueError, RecursionError):
        return None
    return Fields(visitor_id=visitor_id in values, email=email in values)


class Visit(Record):
    role: Role
    document_header: bool | None = None
    page_signal: bool | None = None
    receiver_header: bool | None = None
    completed: bool = False
    browser: Fields | None = None
    receiver: Fields | None = None


def classify(visits: tuple[Visit, ...]) -> Verdict:
    """Blind to fixture settings. Incomplete evidence cannot imply non-transmission."""
    arms = {v.role: v for v in visits}
    if len(visits) != len(ROLES) or set(arms) != set(ROLES):
        return "inconclusive"
    for v in visits:
        on = v.role == "gpc_on"
        if (
            not v.completed
            or v.document_header is not on
            or v.page_signal is not on
            or v.receiver_header is not on
            or v.browser is None
            or v.browser != v.receiver
        ):
            return "inconclusive"
    both = Fields(visitor_id=True, email=True)
    if arms["gpc_off"].browser != both or arms["repeat_off"].browser != both:
        return "no_control"
    signal = arms["gpc_on"].browser
    assert signal is not None
    if signal.visitor_id:
        return "both" if signal.email else "id_only"
    return "email_only" if signal.email else "neither"


# Expected labels are consulted solely for scoring after the blind decision.
EXPECTED: dict[Case, Verdict] = {
    "omit_both": "neither",
    "retain_id": "id_only",
    "retain_both": "both",
    "decoy": "no_control",
    "missing_header": "inconclusive",
}


def matrix() -> list[tuple[Encoding, Case, tuple[Role, ...]]]:
    cells = list(product(ENCODINGS, CASES))
    orders = schedule(6 * len(cells), SEED, 1)
    return [(fmt, case, orders[i * 6 + j]) for j in range(6) for i, (fmt, case) in enumerate(cells)]


class Trial(Record):
    encoding: Encoding
    case: Case
    visits: tuple[Visit, ...]
    verdict: Verdict


class Experiment(Record):
    protocol: Literal["gpc-synthetic-fields-v1"] = "gpc-synthetic-fields-v1"
    browser_version: str
    started_utc: str
    finished_utc: str
    seed: int = SEED
    trials: tuple[Trial, ...]


def score(run: Experiment) -> dict[str, int]:
    """Replay all decisions. Include failed visits and count receiver disagreements."""
    if run.seed != SEED or len(run.trials) != len(matrix()):
        raise ValueError("Incomplete or unexpected matrix")
    matches = agreement = attempts = received = completed = conforms = 0
    for trial, (fmt, case, order) in zip(run.trials, matrix(), strict=True):
        if (trial.encoding, trial.case, tuple(v.role for v in trial.visits)) != (fmt, case, order):
            raise ValueError("Unexpected case or order")
        if trial.verdict != classify(trial.visits):
            raise ValueError("Unreproducible decision")
        matches += trial.verdict == EXPECTED[case]
        for v in trial.visits:
            attempts += 1
            received += v.receiver is not None
            completed += v.completed
            agreement += v.browser is not None and v.receiver == v.browser
            on = v.role == "gpc_on"
            header = on and case != "missing_header"
            fields = Fields(
                visitor_id=case != "decoy" and (not on or case in ("retain_id", "retain_both")),
                email=case != "decoy" and (not on or case == "retain_both"),
            )
            conforms += (
                v.completed
                and v.receiver == fields
                and v.page_signal is on
                and v.document_header is header
                and v.receiver_header is header
            )
    return dict(
        trials=len(run.trials),
        expected_decisions=matches,
        visits=attempts,
        completed=completed,
        decoded_receipts=received,
        matching_field_pairs=agreement,
        expected_visit_states=conforms,
    )
