"""Deterministic provider boundary for the first synthetic vertical slice."""

from datetime import UTC, datetime
from typing import Protocol

from .contracts import (
    POLICY_TEXT,
    Action,
    Commitment,
    Experiment,
    PolicyDocument,
    SourceSpan,
    digest,
)


class UnsupportedPolicy(ValueError):
    pass


class Provider(Protocol):
    def extract(self, document: PolicyDocument) -> list[dict[str, object]]: ...


def make_policy(text: str) -> PolicyDocument:
    """Offsets are Unicode character indices in this exact normalized snapshot."""
    normalized = text.strip().replace("\r\n", "\n")
    return PolicyDocument(
        id="policy-" + digest(normalized)[:16], provenance="local-pasted-text-v1",
        fetched_at=datetime.now(UTC), sha256=digest(normalized), normalized_text=normalized,
        spans=[SourceSpan(start=0, end=len(normalized), exact_text=normalized)],
    )


class MockProvider:
    def extract(self, document: PolicyDocument) -> list[dict[str, object]]:
        if document.normalized_text != POLICY_TEXT:
            raise UnsupportedPolicy(
                "Mock provider supports only the exact bundled policy; general extraction is pending."
            )
        return [{
            "id": "commitment-" + document.sha256[:16],
            "provenance": "deterministic-mock-v1; no model inference",
            "source_document_id": document.id,
            "source_spans": [{"start": 0, "end": len(POLICY_TEXT), "exact_text": POLICY_TEXT}],
            "actor": "fixture operator", "action": "use", "data_type": "advertising_cookie",
            "recipient": None, "purpose": "advertising", "modality": "prohibit",
            "condition": "consent != accepted", "exceptions": [],
            "temporal_constraints": ["before consent"], "scope": "owned_synthetic_fixture",
            "confidence_rationale": "Exact synthetic template; not a calibrated confidence score.",
            "observability": "partial", "unresolved_references": [],
        }]


def extract_commitments(
    document: PolicyDocument, provider: Provider | None = None,
) -> list[Commitment]:
    document = PolicyDocument.model_validate(document.model_dump())
    raw = (provider or MockProvider()).extract(document)
    if not raw or len(raw) > 100:
        raise ValueError("provider output must contain 1–100 commitments")
    commitments = [Commitment.model_validate(item) for item in raw]
    if len({c.id for c in commitments}) != len(commitments):
        raise ValueError("duplicate commitment IDs")
    for commitment in commitments:
        if commitment.source_document_id != document.id:
            raise ValueError("provider referenced an unknown document")
        for span in commitment.source_spans:
            if span.end > len(document.normalized_text) or document.normalized_text[span.start:span.end] != span.exact_text:
                raise ValueError("provider source span does not match policy")
    return commitments


def supported_commitment(commitment: Commitment) -> bool:
    return (
        commitment.modality == "prohibit"
        and commitment.actor == "fixture operator"
        and commitment.recipient is None
        and commitment.purpose == "advertising"
        and commitment.observability == "partial"
        and commitment.action == "use"
        and commitment.data_type == "advertising_cookie"
        and commitment.condition == "consent != accepted"
        and not commitment.exceptions
        and commitment.temporal_constraints == ["before consent"]
        and not commitment.unresolved_references
        and len(commitment.source_spans) == 1
        and commitment.source_spans[0].exact_text == POLICY_TEXT
        and commitment.source_spans[0].start == 0
        and commitment.source_spans[0].end == len(POLICY_TEXT)
    )


def compile_experiments(
    commitment: Commitment, observation_ms: int = 100,
) -> list[Experiment]:
    if not supported_commitment(commitment):
        raise UnsupportedPolicy("No safe fixed template for this commitment")
    experiments: list[Experiment] = []
    for arm in ("no_action", "reject", "accept"):
        actions = [Action(kind="navigate_fixture")]
        if arm == "reject":
            actions.append(Action(kind="click_reject"))
        elif arm == "accept":
            actions.append(Action(kind="click_accept"))
        actions.extend([Action(kind="wait", wait_ms=observation_ms), Action(kind="inspect")])
        experiments.append(Experiment(
            id="experiment-" + arm, provenance="fixed-template-compiler-v1",
            commitment_ids=[commitment.id], arm=arm, actions=actions,
            observation_ms=observation_ms,
            evidence_requirements=["initial snapshot", "verified consent state", "window-end snapshot"],
        ))
    return experiments
