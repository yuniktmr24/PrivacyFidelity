"""Real Chromium tests against owned synthetic ground truth, never live sites."""
import json

import pytest
from privacyfidelity.contracts import Action, Experiment
from privacyfidelity.runtime import run_fixture
from pydantic import ValidationError


def plan(arm):
    actions = [Action(kind="navigate_fixture")]
    if arm != "no_action":
        actions.append(Action(kind="click_" + arm))
    actions += [Action(kind="wait", wait_ms=30), Action(kind="inspect")]
    return Experiment(id="exp-" + arm, provenance="test", commitment_ids=["c1"],
                      arm=arm, actions=actions, observation_ms=30, evidence_requirements=[])


@pytest.mark.parametrize("mode", ["correct", "fault"])
def test_cookie_phases_and_ground_truth(mode):
    observations, failures, version = run_fixture(
        [plan("no_action"), plan("reject"), plan("accept")], mode, "test-run")
    assert failures == []
    assert version != "unavailable"
    assert len(observations) == 8
    for observation in observations:
        names = {cookie.name for cookie in observation.cookies}
        assert "pf_essential" in names  # Essential cookie is a negative control.
        expected_ad = mode == "fault" or (
            observation.arm == "accept" and observation.phase != "initial")
        assert ("pf_ad" in names) == expected_ad
        assert observation.consent_verified
        assert observation.capture_complete
        assert observation.artifact_hash == observation.payload_hash()
        exported = json.dumps(observation.model_dump(mode="json"))
        assert '"value"' not in exported
        assert "127.0.0.1" not in exported
        assert "synthetic;" not in exported


def test_accept_context_does_not_contaminate_later_arms():
    observations, failures, _ = run_fixture(
        [plan("accept"), plan("reject"), plan("no_action")], "correct", "isolation")
    assert failures == []
    initial = [o for o in observations if o.phase == "initial"]
    assert len(initial) == 3
    assert all(o.consent_state == "unset" for o in initial)
    assert all({c.name for c in o.cookies} == {"pf_essential"} for o in initial)


def test_execution_boundary_rejects_bypassed_action_validation():
    invalid = plan("reject").model_copy(update={"actions": [Action(kind="click_accept")]})
    with pytest.raises(ValidationError):
        run_fixture([invalid], "correct", "invalid")


def test_execution_boundary_rejects_duplicate_arms():
    with pytest.raises(ValueError, match="duplicate"):
        run_fixture([plan("accept"), plan("accept")], "correct", "duplicate")
