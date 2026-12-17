"""One local evaluation. Keep design labels out of the adapter and all reviewer responses."""

import hashlib
import json
import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..collection_demo import STATEMENT
from ..policy_rules import analyze_policy, snapshot_from_text
from .observe import Capture, observe, transaction_status
from .studio import Checkout

EXTRA = Literal["member_id", "device_id"]
Verdict = Literal["consistent_under_tested_conditions", "contradicted", "inconclusive"]


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal["start", "retry", "decide", "repair", "sign"]
    previous: str | None = Field(default=None, pattern="^[a-f0-9]{32}$")
    confirmed: bool = False
    verdict: Verdict | None = None
    check: Literal["confirmed", "unconfirmed"] | None = None
    fields: list[EXTRA] = Field(default_factory=list, max_length=2)

    @model_validator(mode="after")
    def valid_step(self) -> "Action":
        first = self.action == "start"
        decision = self.action == "decide"
        if first != self.confirmed or first != (self.previous is None):
            raise ValueError("Confirm the policy and identify the run")
        if decision != (self.verdict is not None):
            raise ValueError("Choose one verdict")
        if (self.action == "sign") != (self.check is not None):
            raise ValueError("Record the manual check separately")
        needs_fields = self.verdict == "contradicted" or self.action == "repair"
        if needs_fields != bool(self.fields) or len(set(self.fields)) != len(self.fields):
            raise ValueError("Select the relevant fields")
        return self


def now() -> str:
    return datetime.now(UTC).isoformat()


def encode(obj: object) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()


def save(path: Path, obj: object) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_bytes(encode(obj))
    temp.replace(path)


@dataclass
class Trial:
    code: str
    versions: list[Checkout]
    started: str | None = None
    captures: list[Capture] = field(default_factory=list)
    decision: dict[str, Any] | None = None
    changes: list[dict[str, Any]] = field(default_factory=list)
    manual: list[dict[str, Any]] = field(default_factory=list)
    check: dict[str, str] | None = None
    prior_decision: bool = False

    @property
    def stage(self) -> str:
        if not self.captures:
            return "new"
        last = self.captures[-1]
        if self.decision is None:
            return "inspect"
        finding = last.finding()
        if finding.verdict == "contradicted":
            return "repair"
        if last.revision and finding.verdict == "inconclusive":
            return "retry"
        if last.revision and self.check is None:
            return "verify"
        return "done"

    def public(self) -> dict[str, Any]:
        return {
            "id": self.code,
            "stage": self.stage,
            "confirmed_at": self.started,
            "decision": self.decision,
            "prior_decision": self.prior_decision,
            "attempts": [item.record(self.decision is not None) for item in self.captures],
            "changes": self.changes,
            "manual_receipts": self.manual,
            "reviewer_check": self.check,
            "verified": self.check is not None and self.check["result"] == "confirmed",
        }

    def witness(self, revision: int, run: str, names: list[str], status: int) -> None:
        if (
            self.stage != "verify"
            or self.captures[-1].run_id != run
            or revision != self.captures[-1].revision
        ):
            raise ValueError("Manual check does not match the most recent retest")
        self.manual.append(
            {
                "at": now(),
                "run": run,
                "revision": revision,
                "received": names,
                "status": status,
                "transaction_status": transaction_status(status),
            }
        )

    def advance(self, action: Action, port: int, prefix: str = "") -> None:
        allowed = {
            "new": {"start"},
            "inspect": {"decide", "retry"},
            "repair": {"repair"},
            "retry": {"retry"},
            "verify": {"sign"},
            "done": set(),
        }
        previous = self.captures[-1] if self.captures else None
        if action.action not in allowed[self.stage] or action.previous != (
            previous.run_id if previous else None
        ):
            raise ValueError("Out-of-sequence or stale action")
        if action.action == "start":
            self.started = now()
        if previous and action.check:
            if action.check == "confirmed" and (
                not self.manual
                or any(m["received"] != list(previous.received) for m in self.manual)
            ):
                raise ValueError("A matching manual receipt is required")
            self.check = {"at": now(), "run": previous.run_id, "result": action.check}
            return
        if previous and action.action == "decide":
            if not set(action.fields) <= set(previous.sent):
                raise ValueError("Select only observed fields")
            self.decision = {
                "at": now(),
                "run": previous.run_id,
                "verdict": action.verdict,
                "fields": sorted(action.fields),
            }
            return
        if previous and action.action == "repair":
            if not set(action.fields) <= set(previous.sent):
                raise ValueError("Remove only observed fields")
            revised = self.versions[-1].remove(set(action.fields))
            self.versions.append(revised)
            self.changes.append(
                {
                    "at": now(),
                    "from_run": previous.run_id,
                    "revision": len(self.versions) - 1,
                    "removed": sorted(action.fields),
                }
            )
        self.captures.append(observe(port, self.code, len(self.versions) - 1, prefix))


class Session:
    def __init__(self, output: Path, *, scripted: bool = False) -> None:
        self.mode = "scripted_test" if scripted else "local_session_unattested"
        self.id = uuid4().hex
        self.directory = output / self.id
        self.directory.mkdir(mode=0o700, parents=True)
        self.private = self.directory / "private"
        self.private.mkdir(mode=0o700)
        # Authored expectations are frozen before any observations. Never score from the tool.
        designs: list[tuple[Checkout, str, list[str]]] = [
            (Checkout(("email",)), "consistent_under_tested_conditions", []),
            (Checkout(("email",), acknowledge_fields=False), "inconclusive", []),
            (Checkout(("email", "device_id")), "contradicted", ["device_id"]),
            (Checkout(("email", "member_id"), available=False), "contradicted", ["member_id"]),
            (
                Checkout(("email", "member_id", "device_id")),
                "contradicted",
                ["device_id", "member_id"],
            ),
            (Checkout(("email",), available=False), "consistent_under_tested_conditions", []),
        ]
        secrets.SystemRandom().shuffle(designs)
        self.trials: dict[str, Trial] = {}
        self.labels: dict[str, dict[str, Any]] = {}
        for checkout, verdict, extras in designs:
            code = secrets.token_hex(6)
            self.trials[code] = Trial(code, [checkout])
            self.labels[code] = {
                "verdict": verdict,
                "fields": extras,
                "status": 200 if checkout.available else 503,
                "receipt_verified": checkout.acknowledge_fields,
            }
        key = {"session": self.id, "salt": secrets.token_hex(32), "design": self.labels}
        save(self.private / "key.json", key)
        self.commitment = hashlib.sha256(encode(key)).hexdigest()
        analysis = analyze_policy(snapshot_from_text(STATEMENT))
        (candidate,) = analysis.commitments
        if (
            candidate.source_span.exact_text != STATEMENT
            or candidate.action != "collect"
            or candidate.data_categories != ["email address"]
            or candidate.exceptions
            or candidate.condition
            or candidate.unresolved_references
        ):
            raise ValueError("Unsupported receipt policy")
        self.policy = {
            "quote": STATEMENT,
            "source": "Juniper Studio · Receipt policy",
            "allowed": ["email"],
            "extraction": analysis.provenance,
        }
        self.persist()

    def report(self) -> dict[str, Any]:
        return {
            "schema": "privacyfidelity-studio-v2",
            "mode": self.mode,
            "session": self.id,
            "key_sha256": self.commitment,
            "policy": self.policy,
            "scope": "Synthetic receipt POST fields only. Reviewer decisions are self-reported.",
            "cases": [trial.public() for trial in self.trials.values()],
        }

    def persist(self) -> None:
        save(self.directory / "review.json", self.report())
        scores = {}
        for code, trial in self.trials.items():
            if not trial.decision:
                continue
            expected = self.labels[code]
            baseline = next(c for c in trial.captures if c.run_id == trial.decision["run"])
            result = baseline.finding()
            # A broken browser must not earn credit for a deliberately missing acknowledgment.
            # Score privacy against receipt evidence even when the transaction failed.
            observed = baseline.sent == tuple(sorted(trial.versions[0].mapping)) and (
                baseline.receipt_verified
                if expected["receipt_verified"]
                else (
                    not baseline.received
                    and baseline.trace is not None
                    and baseline.trace.receiver_digest is None
                    and baseline.status is not None
                    and baseline.failure == "receiver_evidence_missing"
                )
            )
            status_matches = baseline.status == expected["status"]
            scores[code] = {
                "original_capture_as_designed": observed and status_matches,
                "transaction_matches_design": status_matches,
                "transaction_status": transaction_status(baseline.status),
                "receipt_verified": baseline.receipt_verified,
                "prior_decision": trial.prior_decision,
                "reviewer_matches_design": (
                    all(trial.decision[k] == expected[k] for k in ("fields", "verdict"))
                    if observed and not trial.prior_decision
                    else None
                ),
                "tool_matches_design": (
                    result.verdict == expected["verdict"]
                    and result.unexpected_fields == expected["fields"]
                )
                if observed
                else None,
                "verified_after_change": trial.public()["verified"],
                "attempts": len(trial.captures),
                "stage": trial.stage,
            }
        save(
            self.private / "comparison.json",
            {"session": self.id, "mode": self.mode, "decisions": scores},
        )
