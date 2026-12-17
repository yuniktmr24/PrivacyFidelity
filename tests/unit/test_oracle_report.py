from datetime import UTC, datetime, timedelta

import pytest
from privacyfidelity.contracts import POLICY_TEXT, CookieMetadata, EvidenceBundle, Observation
from privacyfidelity.policy import compile_experiments, extract_commitments, make_policy
from privacyfidelity.report import render_html
from privacyfidelity.verify import assess


def bundle_with_snapshots(ad_before_consent=False, ad_after_accept=True):
    policy = make_policy(POLICY_TEXT)
    commitments = extract_commitments(policy)
    experiments = compile_experiments(commitments[0], observation_ms=100)
    observations = []
    for experiment in experiments:
        phases = ["initial", "window_end"] if experiment.arm == "no_action" else ["initial", "post_action", "window_end"]
        for index, phase in enumerate(phases):
            state = "unset" if phase == "initial" or experiment.arm == "no_action" else {"reject": "rejected", "accept": "accepted"}[experiment.arm]
            cookies = [CookieMetadata(name="pf_essential", category="essential", secure=False, http_only=False, same_site="Strict")]
            if ad_before_consent or (ad_after_accept and state == "accepted"):
                cookies.append(CookieMetadata(name="pf_ad", category="advertising", secure=False, http_only=False, same_site="Strict"))
            observation = Observation.model_construct(
                id=experiment.id + phase, provenance="unit-synthetic", experiment_id=experiment.id,
                arm=experiment.arm, run_id="unit-run", event_time=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(milliseconds=index * 200),
                phase=phase, cookies=cookies, consent_state=state, consent_verified=True,
                capture_complete=True, limitations=[], artifact_hash="0" * 64,
            )
            observations.append(Observation.model_validate({**observation.model_dump(), "artifact_hash": observation.payload_hash()}))
    return EvidenceBundle(
        id="bundle-unit", provenance="unit-synthetic", run_id="unit-run", policy=policy,
        commitments=commitments, experiments=experiments, observations=observations, failures=[],
        software_version="test", browser_version="unit-only", fixture_mode="correct",
    )


@pytest.mark.parametrize("before,after,expected", [
    (False, True, "consistent_under_tested_conditions"),
    (False, False, "consistent_under_tested_conditions"),
    (True, True, "contradicted"),
])
def test_fixture_oracle_does_not_confuse_permission_with_obligation(before, after, expected):
    report = assess(bundle_with_snapshots(before, after))
    assert report.findings[0].verdict == expected
    assert report.sufficient_obligations == report.eligible_obligations == 3


def test_fixture_mode_is_not_an_oracle_input():
    bundle = bundle_with_snapshots()
    assert assess(bundle).findings[0].verdict == assess(bundle.model_copy(update={"fixture_mode": "fault"})).findings[0].verdict


def test_missing_evidence_is_not_consistency():
    bundle = bundle_with_snapshots().model_copy(update={"observations": []})
    report = assess(bundle)
    assert report.findings[0].verdict == "inconclusive"
    assert report.sufficient_obligations == 0
    assert report.eligible_obligations == 3


def test_execution_failure_does_not_pass():
    bundle = bundle_with_snapshots().model_copy(update={"failures": ["capture failed"]})
    assert assess(bundle).findings[0].verdict == "inconclusive"


def test_replay_validates_hashes():
    bundle = bundle_with_snapshots()
    payload = bundle.model_dump(mode="json")
    payload["observations"][0]["consent_state"] = "accepted"
    with pytest.raises(ValueError, match="hash"):
        EvidenceBundle.model_validate_json(__import__('json').dumps(payload))


def test_html_escapes_free_text_and_has_no_script():
    report = assess(bundle_with_snapshots())
    report = report.model_copy(update={"risk_context": '<script>alert("x")</script>'})
    rendered = render_html(report)
    assert "<script>" not in rendered
    assert "&lt;script&gt;" in rendered
    assert "default-src 'none'" in rendered


def test_dangling_report_reference_is_rejected():
    report = assess(bundle_with_snapshots())
    finding = report.findings[0].model_copy(update={"evidence_ids": ["not-real"]})
    with pytest.raises(ValueError, match="dangling"):
        render_html(report.model_copy(update={"findings": [finding]}))
