"""Policy-analysis contracts, separate from the v0.2 synthetic runtime contract."""
from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .contracts import SourceSpan, digest


class PolicyInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    url: str | None = Field(default=None, max_length=2048)
    text: str | None = Field(default=None, max_length=100_000)
    direct_policy: bool = False
    provider: Literal["rules", "ollama", "openai"] = "rules"
    openai_model: Literal["gpt-5.4-mini", "gpt-5.4-nano", "gpt-5.4"] = "gpt-5.4-mini"
    allow_external: bool = False

    @model_validator(mode="after")
    def one_input(self) -> Self:
        if bool(self.url and self.url.strip()) == bool(self.text and self.text.strip()):
            raise ValueError("Provide either a website URL or policy text.")
        return self


class PolicySnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal["0.6.0"] = "0.6.0"
    id: str
    provenance: str
    url: str | None
    final_url: str | None
    fetched_at: datetime
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    normalized_text: str = Field(min_length=1, max_length=100_000)
    title: str
    locale: str
    extraction_version: Literal["html-text-v1", "pasted-text-v1"]

    @model_validator(mode="after")
    def integrity(self) -> Self:
        if digest(self.normalized_text) != self.sha256 or self.fetched_at.tzinfo is None:
            raise ValueError("Invalid policy snapshot hash or time")
        return self


class PolicyCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal["0.6.0"] = "0.6.0"
    id: str
    source_document_id: str
    source_span: SourceSpan
    actor: str | None
    action: str | None
    data_categories: list[str]
    recipient: str | None
    purpose: str | None
    modality: Literal["declare", "require", "permit", "prohibit", "unknown"]
    condition: str | None
    exceptions: list[str]
    temporal_constraints: list[str]
    observability: Literal["partial", "none", "unknown"]
    unresolved_references: list[str]
    rationale: str
    review_required: Literal[True] = True


class ReviewRequest(BaseModel):
    """Local reviewer attestation, not authenticated independent validation."""
    model_config = ConfigDict(extra="forbid", strict=True)
    candidate_id: str = Field(min_length=1, max_length=200)
    expected_revision: int = Field(ge=0, le=200)
    reviewer: str = Field(min_length=1, max_length=120)
    note: str = Field(min_length=1, max_length=2000)
    decision: Literal["confirmed", "corrected", "excluded"]
    interpretation: PolicyCandidate

    @model_validator(mode="after")
    def bounded_review(self) -> Self:
        if not self.reviewer.strip() or not self.note.strip():
            raise ValueError("Reviewer and rationale are required")
        for key in ("actor", "action", "recipient", "purpose", "condition", "rationale"):
            value = getattr(self.interpretation, key)
            if value is not None and len(value) > 4000:
                raise ValueError("Review field too long")
        for key in ("data_categories", "exceptions", "temporal_constraints", "unresolved_references"):
            values = getattr(self.interpretation, key)
            if len(values) > 64 or any(len(value) > 1000 for value in values):
                raise ValueError("Review list too long")
        return self


class ReviewEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    candidate_id: str
    revision: int = Field(ge=1, le=200)
    reviewed_at: datetime
    reviewer: str = Field(min_length=1, max_length=120)
    note: str = Field(min_length=1, max_length=2000)
    decision: Literal["confirmed", "corrected", "excluded"]
    interpretation: PolicyCandidate


def validate_review(original: PolicyCandidate, previous: PolicyCandidate,
                    interpretation: PolicyCandidate, decision: str) -> None:
    for key in ("id", "schema_version", "source_document_id", "source_span", "review_required"):
        if getattr(original, key) != getattr(interpretation, key):
            raise ValueError("Original identity and source evidence cannot be edited")
    changed = interpretation != previous
    if decision == "corrected" and not changed:
        raise ValueError("A correction must change the interpretation")
    if decision != "corrected" and changed:
        raise ValueError("Use corrected to change an interpretation")


class ModelRun(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider: Literal["ollama", "openai"] = "ollama"
    model: str
    model_digest: str | None
    runtime_version: str
    prompt_version: str
    prompt_sha256: str
    context_tokens: int | None = 32768
    max_output_tokens: int = 4096
    seed: int | None = 0
    temperature: float | None
    input_characters: int
    input_tokens: int | None = None
    output_tokens: int | None = None
    estimated_cost_usd: float | None = None
    pricing_version: str | None = None
    elapsed_seconds: float


class PolicyAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal["0.6.0"] = "0.6.0"
    id: str
    provenance: Literal["rules-baseline-v1", "ollama-extraction-v1", "openai-extraction-v1"] = "rules-baseline-v1"
    policy_analysis_only: Literal[True] = True
    model_run: ModelRun | None = None
    document: PolicySnapshot
    commitments: list[PolicyCandidate]
    review_notes: list[str]
    limitations: list[str]
    mappings: list[dict[str, str]]
    reviews: list[ReviewEvent] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def citations(self) -> Self:
        if (self.provenance != "rules-baseline-v1") != (self.model_run is not None):
            raise ValueError("Model provenance mismatch")
        if self.model_run and self.provenance != self.model_run.provider + "-extraction-v1":
            raise ValueError("Model provider mismatch")
        if len({c.id for c in self.commitments}) != len(self.commitments):
            raise ValueError("Duplicate commitment IDs")
        for c in self.commitments:
            span = c.source_span
            if c.source_document_id != self.document.id or span.end > len(self.document.normalized_text):
                raise ValueError("Invalid source reference")
            if self.document.normalized_text[span.start:span.end] != span.exact_text:
                raise ValueError("Source span mismatch")
        originals = {candidate.id: candidate for candidate in self.commitments}
        latest: dict[str, ReviewEvent] = {}
        for event in self.reviews:
            original = originals.get(event.candidate_id)
            previous = latest.get(event.candidate_id)
            if original is None or event.revision != (previous.revision + 1 if previous else 1):
                raise ValueError("Invalid review sequence or candidate")
            if event.reviewed_at.tzinfo is None or not event.reviewer.strip() or not event.note.strip():
                raise ValueError("Invalid review attribution")
            validate_review(original, previous.interpretation if previous else original,
                            event.interpretation, event.decision)
            latest[event.candidate_id] = event
        return self


def export_policy_schemas(directory: str) -> None:
    import json
    from pathlib import Path

    output = Path(directory)
    output.mkdir(parents=True, exist_ok=True)
    for model in (PolicyInput, PolicySnapshot, PolicyCandidate, ReviewRequest, ReviewEvent, PolicyAnalysis):
        (output / f"{model.__name__}.schema.json").write_text(
            json.dumps(model.model_json_schema(), indent=2) + "\n", encoding="utf-8"
        )
