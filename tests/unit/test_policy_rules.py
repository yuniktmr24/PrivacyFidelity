"""Synthetic regression checks; these do not establish semantic precision or recall."""
import json
from pathlib import Path
from typing import Any

import pytest
from privacyfidelity.policy_contracts import PolicyAnalysis
from privacyfidelity.policy_rules import analyze_policy, snapshot_from_text
from pydantic import ValidationError

CORPUS = json.loads((Path(__file__).parents[2] / "benchmark/policy_snippets.json").read_text())


@pytest.mark.parametrize("case", CORPUS["snippets"], ids=lambda case: case["id"])
def test_synthetic_regression(case: dict[str, Any]) -> None:
    report = analyze_policy(snapshot_from_text(case["text"]))
    assert len(report.commitments) == case["expected_count"]
    for candidate in report.commitments:
        assert candidate.action == case["expected_action"]
        assert candidate.modality == case["expected_modality"]
        assert candidate.observability == case["expected_observability"]
        span = candidate.source_span
        assert report.document.normalized_text[span.start:span.end] == span.exact_text
    assert report.policy_analysis_only
    assert report.provenance == "rules-baseline-v1"


def test_normalization_and_unicode_spans() -> None:
    report = analyze_policy(snapshot_from_text("  Café 👋\r\n\tWe may collect email addresses.\nWe use cookies  "))
    assert report.document.normalized_text == "Café 👋\nWe may collect email addresses.\nWe use cookies"
    assert len(report.commitments) == 2
    assert report.commitments[0].source_span.start == len("Café 👋\n")
    PolicyAnalysis.model_validate(report.model_dump())


def test_conditions_exceptions_temporal_and_references() -> None:
    report = analyze_policy(snapshot_from_text(
        "We use cookies only after consent.\n"
        "We retain such personal information for 30 days unless you request deletion."
    ))
    assert report.commitments[0].condition == "only after consent"
    assert report.commitments[0].temporal_constraints == ["after consent"]
    assert report.commitments[1].exceptions == ["unless you request deletion"]
    assert report.commitments[1].unresolved_references


def test_mapping_requires_relevant_excerpt() -> None:
    assert not analyze_policy(snapshot_from_text("We collect email addresses.")).mappings
    report = analyze_policy(snapshot_from_text("We use cookies for analytics only after consent."))
    assert {m["assessment_objective_id"] for m in report.mappings} == {"PT-04", "PT-05d."}
    assert all("candidate" in m["status"] for m in report.mappings)


def test_bounds_and_truncation() -> None:
    with pytest.raises(ValueError):
        snapshot_from_text(" " * 100_001)
    with pytest.raises(ValueError):
        snapshot_from_text("\n \t")
    report = analyze_policy(snapshot_from_text("We collect personal information.\n" * 201))
    assert len(report.commitments) == 200
    assert any("truncated" in note for note in report.review_notes)


def test_tampered_spans_fail_validation() -> None:
    report = analyze_policy(snapshot_from_text("We collect personal information."))
    data = report.model_dump()
    data["commitments"][0]["source_span"]["exact_text"] = "Invented statement"
    with pytest.raises(ValidationError, match="Source span mismatch"):
        PolicyAnalysis.model_validate(data)


def test_scripts_are_only_source_text() -> None:
    text = '<script>throw Error("never run")</script>\nWe may collect personal information.'
    report = analyze_policy(snapshot_from_text(text))
    assert len(report.commitments) == 1
    assert report.document.normalized_text == text
    assert report.commitments[0].review_required
    assert "pending" == CORPUS["human_validation"]


def test_repeated_action_has_unresolved_negation_scope() -> None:
    candidate = analyze_policy(snapshot_from_text(
        "We do not collect email addresses and collect location data."
    )).commitments[0]
    assert candidate.action is None
    assert candidate.modality == "unknown"


def test_contracted_negative() -> None:
    candidate = analyze_policy(snapshot_from_text(
        "We don't collect personal information."
    )).commitments[0]
    assert candidate.modality == "prohibit"
