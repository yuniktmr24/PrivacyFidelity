"""Adversarial validation of fixture evidence; not a public-runtime security audit."""

import json
from datetime import datetime, timezone

import pytest
from privacyfidelity.contracts import (
    POLICY_TEXT,
    Action,
    CookieMetadata,
    EvidenceBundle,
    Experiment,
    Observation,
    PolicyDocument,
    digest,
)
from pydantic import ValidationError


def policy_data():
    return dict(id="policy", provenance="owned synthetic test", fetched_at=datetime.now(timezone.utc),
                sha256=digest(POLICY_TEXT), normalized_text=POLICY_TEXT,
                spans=[dict(start=0, end=len(POLICY_TEXT), exact_text=POLICY_TEXT)])


def commitment_data():
    return dict(id="commitment", provenance="owned synthetic test", source_document_id="policy",
                source_spans=policy_data()["spans"], actor="fixture", action="use",
                data_type="advertising cookies", recipient=None, purpose="advertising",
                modality="prohibit", condition="before consent", exceptions=[],
                temporal_constraints=[], confidence_rationale="exact synthetic statement",
                observability="partial", unresolved_references=[])


def experiment_data():
    return dict(id="experiment", provenance="owned synthetic test", commitment_ids=["commitment"],
                arm="no_action", actions=[dict(kind="navigate_fixture"), dict(kind="wait", wait_ms=100),
                                          dict(kind="inspect")], observation_ms=100, evidence_requirements=[])


def observation_data(**updates):
    # model_construct is used only to compute a candidate digest, never to validate evidence.
    payload = dict(id="observation", provenance="owned synthetic test", experiment_id="experiment",
                   arm="no_action", run_id="run", event_time=datetime.now(timezone.utc), phase="initial",
                   cookies=[], consent_state="unset", consent_verified=True, capture_complete=True,
                   limitations=[], artifact_hash="0" * 64)
    payload.update(updates)
    payload["artifact_hash"] = Observation.model_construct(**payload).payload_hash()
    return payload


def bundle_data():
    return dict(id="bundle", provenance="owned synthetic test", run_id="run",
                policy=policy_data(), commitments=[commitment_data()], experiments=[experiment_data()],
                observations=[observation_data()], failures=[], software_version="test",
                browser_version="not executed", fixture_mode="correct")


def test_valid_constructed_fixture_roundtrip():
    bundle = EvidenceBundle.model_validate(bundle_data())
    assert EvidenceBundle.model_validate_json(bundle.model_dump_json()) == bundle


@pytest.mark.parametrize("mutation", ["hash", "quote", "oversized_end", "timezone"])
def test_policy_snapshot_rejects_invalid_provenance(mutation):
    payload = policy_data()
    if mutation == "hash":
        payload["sha256"] = "0" * 64
    elif mutation == "quote":
        payload["spans"][0]["exact_text"] = "invented quotation"
    elif mutation == "oversized_end":
        payload["spans"][0]["end"] += 1
    else:
        payload["fetched_at"] = datetime(2026, 1, 1)
    with pytest.raises(ValidationError):
        PolicyDocument.model_validate(payload)


@pytest.mark.parametrize("payload", [dict(kind="execute", code="print('injected')"),
    dict(kind="navigate_fixture", url="http://169.254.169.254/"), dict(kind="wait", wait_ms=2001),
    dict(kind="wait", wait_ms=0), dict(kind="inspect", wait_ms=1), dict(kind="wait", wait_ms="100")])
def test_action_dsl_rejects_unknown_fields_and_unbounded_actions(payload):
    with pytest.raises(ValidationError):
        Action.model_validate(payload)


@pytest.mark.parametrize("mutation", ["budget", "order", "extra_action", "repeat", "public_scope"])
def test_experiment_rejects_template_escape(mutation):
    payload = experiment_data()
    if mutation == "budget":
        payload["observation_ms"] = 101
    elif mutation == "order":
        payload["actions"].reverse()
    elif mutation == "extra_action":
        payload["actions"].insert(1, dict(kind="click_accept"))
    elif mutation == "repeat":
        payload["repetition_count"] = 1000
    else:
        payload["scope"] = "public"
    with pytest.raises(ValidationError):
        Experiment.model_validate(payload)


@pytest.mark.parametrize("extra", [{"value": "synthetic-secret"}, {"domain": "private.example"},
                                   {"name": "session_token"}, {"category": "essential"}])
def test_cookie_metadata_rejects_values_unknown_names_and_wrong_categories(extra):
    payload = dict(name="pf_ad", category="advertising", secure=False, http_only=False, same_site="Lax")
    payload.update(extra)
    with pytest.raises(ValidationError):
        CookieMetadata.model_validate(payload)


def test_mutated_observation_hash_rejected():
    payload = observation_data()
    payload["consent_state"] = "accepted"
    with pytest.raises(ValidationError, match="hash mismatch"):
        Observation.model_validate(payload)


@pytest.mark.parametrize("mutation", ["policy", "commitment", "experiment", "run", "arm", "quote", "span_end", "duplicate"])
def test_bundle_rejects_dangling_or_misattributed_evidence(mutation):
    payload = bundle_data()
    if mutation == "policy":
        payload["commitments"][0]["source_document_id"] = "absent"
    elif mutation == "commitment":
        payload["experiments"][0]["commitment_ids"] = ["absent"]
    elif mutation == "experiment":
        payload["observations"] = [observation_data(experiment_id="absent")]
    elif mutation == "run":
        payload["observations"] = [observation_data(run_id="other")]
    elif mutation == "arm":
        payload["observations"] = [observation_data(arm="accept")]
    elif mutation == "quote":
        payload["commitments"][0]["source_spans"][0]["exact_text"] = "invented"
    elif mutation == "span_end":
        payload["commitments"][0]["source_spans"][0]["end"] += 1
    else:
        payload["observations"] *= 2
    with pytest.raises(ValidationError):
        EvidenceBundle.model_validate(payload)


def test_serialized_mutated_evidence_is_revalidated():
    bundle = EvidenceBundle.model_validate(bundle_data())
    payload = json.loads(bundle.model_dump_json())
    payload["observations"][0]["capture_complete"] = False
    with pytest.raises(ValidationError, match="hash mismatch"):
        EvidenceBundle.model_validate_json(json.dumps(payload))
