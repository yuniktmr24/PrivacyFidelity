"""Versioned evidence contracts; fixture-only, no arbitrary runtime targets."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION: Literal["0.2.0"] = "0.2.0"
POLICY_TEXT = "Advertising cookies are used only after consent."
Arm = Literal["no_action", "reject", "accept"]
Verdict = Literal[
    "contradicted", "potential_discrepancy", "consistent_under_tested_conditions",
    "inconclusive", "not_externally_verifiable",
]


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    schema_version: Literal["0.2.0"] = SCHEMA_VERSION
    id: str = Field(min_length=1)
    provenance: str = Field(min_length=1)


class SourceSpan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    exact_text: str = Field(min_length=1)

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.end <= self.start:
            raise ValueError("source span must have positive length")
        return self


class PolicyDocument(Contract):
    url: Literal["fixture://consent-policy"] = "fixture://consent-policy"
    final_url: Literal["fixture://consent-policy"] = "fixture://consent-policy"
    fetched_at: datetime
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    normalized_text: str = Field(min_length=1, max_length=100_000)
    extraction_version: Literal["mock-exact-v1"] = "mock-exact-v1"
    locale: Literal["en"] = "en"
    spans: list[SourceSpan]

    @model_validator(mode="after")
    def valid_snapshot(self) -> Self:
        if self.fetched_at.tzinfo is None:
            raise ValueError("timezone required")
        if digest(self.normalized_text) != self.sha256:
            raise ValueError("policy hash mismatch")
        for span in self.spans:
            if span.end > len(self.normalized_text) or self.normalized_text[span.start:span.end] != span.exact_text:
                raise ValueError("source span does not match snapshot")
        return self


class Commitment(Contract):
    source_document_id: str
    source_spans: list[SourceSpan] = Field(min_length=1)
    actor: str
    action: str
    data_type: str
    recipient: str | None
    purpose: str | None
    modality: Literal["require", "permit", "prohibit", "unknown"]
    condition: str | None
    exceptions: list[str]
    temporal_constraints: list[str]
    scope: Literal["owned_synthetic_fixture"] = "owned_synthetic_fixture"
    confidence_rationale: str
    observability: Literal["full", "partial", "none", "unknown"]
    unresolved_references: list[str]


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    kind: Literal["navigate_fixture", "wait", "click_reject", "click_accept", "inspect"]
    wait_ms: int = Field(default=0, ge=0, le=2000)

    @model_validator(mode="after")
    def bounded(self) -> Self:
        if (self.kind == "wait") != (self.wait_ms > 0):
            raise ValueError("only wait actions have a positive wait_ms")
        return self


class Experiment(Contract):
    commitment_ids: list[str] = Field(min_length=1)
    arm: Arm
    initial_state: Literal["fresh_context"] = "fresh_context"
    actions: list[Action] = Field(min_length=1, max_length=6)
    observation_ms: int = Field(ge=1, le=2000)
    repetition_count: Literal[1] = 1
    seed: Literal[0] = 0
    scope: Literal["owned_synthetic_fixture"] = "owned_synthetic_fixture"
    authorization: Literal["bundled_fixture_only"] = "bundled_fixture_only"
    instrumentation_version: Literal["playwright-cookie-snapshot-v1"] = "playwright-cookie-snapshot-v1"
    evidence_requirements: list[str]

    @model_validator(mode="after")
    def fixed_plan(self) -> Self:
        expected = ["navigate_fixture"]
        if self.arm != "no_action":
            expected.append("click_" + self.arm)
        expected += ["wait", "inspect"]
        if [a.kind for a in self.actions] != expected:
            raise ValueError("only the fixed arm-specific template is allowed")
        if sum(a.wait_ms for a in self.actions) != self.observation_ms:
            raise ValueError("wait budget differs from observation window")
        return self


class CookieMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    # Only known synthetic categories are exported; arbitrary names/values never leave memory.
    name: Literal["pf_ad", "pf_essential"]
    category: Literal["advertising", "essential"]
    classification_source: Literal["owned-fixture-manifest-v1"] = "owned-fixture-manifest-v1"
    secure: bool
    http_only: bool
    same_site: Literal["Strict", "Lax", "None"]

    @model_validator(mode="after")
    def category_matches(self) -> Self:
        if (self.name == "pf_ad") != (self.category == "advertising"):
            raise ValueError("fixture cookie category mismatch")
        return self


class Observation(Contract):
    experiment_id: str
    arm: Arm
    run_id: str
    event_time: datetime
    phase: Literal["initial", "post_action", "window_end"]
    event_type: Literal["cookie_snapshot"] = "cookie_snapshot"
    cookies: list[CookieMetadata]
    consent_state: Literal["unset", "rejected", "accepted", "unknown"]
    consent_verified: bool
    capture_complete: bool
    limitations: list[str]
    artifact_hash: str = Field(pattern=r"^[a-f0-9]{64}$")

    def payload_hash(self) -> str:
        payload = self.model_dump(mode="json", exclude={"artifact_hash"})
        return digest(json.dumps(payload, sort_keys=True, separators=(",", ":")))

    @model_validator(mode="after")
    def valid_evidence(self) -> Self:
        if self.event_time.tzinfo is None:
            raise ValueError("timezone required")
        if self.payload_hash() != self.artifact_hash:
            raise ValueError("observation hash mismatch")
        if len({c.name for c in self.cookies}) != len(self.cookies):
            raise ValueError("duplicate cookie metadata")
        return self


class Finding(Contract):
    commitment_id: str
    experiment_ids: list[str]
    verdict: Verdict
    evidence_ids: list[str]
    oracle_version: Literal["fixture-consent-v1"] = "fixture-consent-v1"
    conditions_exercised: list[str]
    missing_evidence: list[str]
    alternative_explanations: list[str]
    human_review_guidance: str
    mapping_ids: list[str]


class Coverage(Contract):
    experiment_id: str
    obligation: str
    status: Literal["not_attempted", "attempted", "exercised", "evidence_sufficient", "unobservable", "inconclusive"]
    reason: str


class ControlMapping(Contract):
    framework: str
    framework_version: str
    control_id: str
    assessment_objective_id: str | None
    official_source: str
    supporting_evidence_types: list[str]
    partial_scope: str
    gaps: list[str]
    applicability: str
    reviewer: str | None
    status: Literal["candidate", "reviewed"]


class EvidenceBundle(Contract):
    run_id: str
    policy: PolicyDocument
    commitments: list[Commitment] = Field(min_length=1)
    experiments: list[Experiment] = Field(min_length=1)
    observations: list[Observation]
    failures: list[str]
    software_version: str
    browser_version: str
    model_version: Literal["deterministic-mock-v1"] = "deterministic-mock-v1"
    fixture_mode: Literal["correct", "fault"]
    fixture_version: Literal["consent-cookie-v1"] = "consent-cookie-v1"

    @model_validator(mode="after")
    def references(self) -> Self:
        for group in (self.commitments, self.experiments, self.observations):
            if len({v.id for v in group}) != len(group):
                raise ValueError("duplicate IDs")
        commitments = {c.id for c in self.commitments}
        experiments = {e.id: e for e in self.experiments}
        for c in self.commitments:
            if c.source_document_id != self.policy.id:
                raise ValueError("unknown policy reference")
            for span in c.source_spans:
                if span.end > len(self.policy.normalized_text) or self.policy.normalized_text[span.start:span.end] != span.exact_text:
                    raise ValueError("commitment source attribution mismatch")
        for e in self.experiments:
            if not set(e.commitment_ids) <= commitments:
                raise ValueError("unknown commitment reference")
        seen: set[tuple[str, str]] = set()
        previous: dict[str, datetime] = {}
        for o in self.observations:
            if o.experiment_id not in experiments or o.run_id != self.run_id:
                raise ValueError("unknown experiment/run reference")
            if experiments[o.experiment_id].arm != o.arm:
                raise ValueError("observation arm mismatch")
            key = (o.experiment_id, o.phase)
            if key in seen:
                raise ValueError("duplicate phase observation")
            seen.add(key)
            if o.experiment_id in previous and o.event_time < previous[o.experiment_id]:
                raise ValueError("out of order evidence")
            previous[o.experiment_id] = o.event_time
        return self


class Report(Contract):
    bundle: EvidenceBundle
    findings: list[Finding]
    coverage: list[Coverage]
    mappings: list[ControlMapping]
    eligible_obligations: int = Field(ge=0)
    sufficient_obligations: int = Field(ge=0)
    risk_context: str
    limitations: list[str]

    @model_validator(mode="after")
    def report_references(self) -> Self:
        commitments = {c.id for c in self.bundle.commitments}
        experiments = {e.id for e in self.bundle.experiments}
        observations = {o.id for o in self.bundle.observations}
        mappings = {m.id for m in self.mappings}
        for group in (self.findings, self.coverage, self.mappings):
            if len({item.id for item in group}) != len(group):
                raise ValueError("duplicate report IDs")
        for finding in self.findings:
            if (finding.commitment_id not in commitments
                    or not set(finding.experiment_ids) <= experiments
                    or not set(finding.evidence_ids) <= observations
                    or not set(finding.mapping_ids) <= mappings):
                raise ValueError("dangling finding reference")
        if any(c.experiment_id not in experiments for c in self.coverage):
            raise ValueError("dangling coverage reference")
        if len({c.experiment_id for c in self.coverage}) != len(self.coverage):
            raise ValueError("duplicate experiment coverage")
        if self.eligible_obligations != len(self.coverage):
            raise ValueError("coverage denominator mismatch")
        if self.sufficient_obligations != sum(c.status == "evidence_sufficient" for c in self.coverage):
            raise ValueError("coverage numerator mismatch")
        return self


def export_schemas(directory: str) -> None:
    from pathlib import Path

    destination = Path(directory)
    destination.mkdir(parents=True, exist_ok=True)
    for model in (PolicyDocument, Commitment, Experiment, Observation, Finding,
                  Coverage, ControlMapping, EvidenceBundle, Report):
        (destination / f"{model.__name__}.schema.json").write_text(
            json.dumps(model.model_json_schema(), indent=2) + "\n", encoding="utf-8"
        )
