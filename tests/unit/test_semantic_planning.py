"""Control each model response separately and test the original source bindings."""

import json
from unittest.mock import patch

import pytest
from privacyfidelity.evaluation import full_policy, semantic, workshop
from privacyfidelity.policy_contracts import ModelRun
from privacyfidelity.policy_model import ModelError

NOTICE = (
    "If you withdraw permission, we immediately clear your analytics cookie. "
    "Our support team can assist with bookings."
)
ATOM = dict(
    source_id=1,
    actor="site",
    action="remove",
    object="analytics_cookie",
    recipient="unspecified",
    force="declare",
    condition="withdrawal",
    timing="immediate",
    action_text="clear your analytics cookie",
    condition_text="If you withdraw permission",
    timing_text="immediately",
    exceptions=[],
    unresolved=False,
)


def fake_model(responses):
    def call(doc, **kwargs):
        run = ModelRun(
            model="fixture",
            model_digest="1" * 64,
            runtime_version="unit",
            prompt_version=kwargs["version_id"],
            prompt_sha256="1" * 64,
            temperature=0.0,
            input_characters=len(doc.normalized_text),
            elapsed_seconds=0.2,
        )
        return json.dumps(responses.pop(0)), run

    return call


def result(atoms, checks=None, text=NOTICE):
    replies = [dict(commitments=atoms)]
    if checks is not None:
        replies.append(dict(checks=checks))
    review = full_policy.new_review()
    with patch.object(semantic, "infer_local", side_effect=fake_model(replies)):
        full_policy.extract(review, text, planner="semantic")
    assert not replies
    return review


def opinion(verdict="entailed"):
    return dict(id=1, verdict=verdict, reason="Controlled second pass")


def test_nearby_support_sentence_does_not_veto_the_action():
    r = result([ATOM], [opinion()])
    (item,) = r["items"]
    assert item["stage"] == "ready" and item["feature"] == "withdrawal"
    assert len(r["model_runs"]) == 2
    for name in ("timing", "condition", "action"):
        a = item["semantic"]["anchors"][name]
        assert NOTICE[a["start"] : a["end"]] == a["exact_text"] == ATOM[name + "_text"]
    with pytest.raises(ValueError):
        full_policy.advance(
            r, item, full_policy.Step(session=r["session"], version=0, action="run")
        )


def test_two_actions_do_not_borrow_a_deadline():
    t = "On withdrawal we clear preferences immediately and delete the analytics cookie when the session ends."
    delayed = dict(
        ATOM,
        action_text="delete the analytics cookie",
        condition_text="On withdrawal",
        timing="session_end",
        timing_text="when the session ends",
    )
    preferences = dict(
        delayed,
        object="other",
        action_text="clear preferences",
        timing="immediate",
        timing_text="immediately",
    )
    items = result([preferences, delayed], text=t)["items"]
    assert all(i["stage"] == "outside" for i in items)
    assert "session" in items[1]["plan"]
    bad_scope = dict(delayed, timing="immediate", timing_text="immediately")
    review = result([preferences, bad_scope], [opinion("contradicted")], t)
    assert review["items"][1]["semantic"]["verification"]["verdict"] == "contradicted"
    assert not review["items"][1]["feature"]


@pytest.mark.parametrize(
    "change",
    [
        dict(timing_text="now"),
        dict(condition_text=""),
        dict(action_text="erase the database"),
        dict(exceptions=["bookings"]),
        dict(unresolved=True),
        dict(force="permit"),
        dict(actor="unknown"),
        dict(timing="next_visit"),
        dict(timing="duration"),
        dict(object="advertising_cookie"),
        dict(force="prohibit"),
        dict(condition="unknown"),
    ],
)
def test_unsupported_does_not_run_or_call_verifier(change):
    r = result([dict(ATOM, **change)])
    assert r["items"][0]["stage"] == "outside" and len(r["model_runs"]) == 1


def test_repeated_probe_cannot_control_the_same_setting_twice():
    r = result([ATOM, ATOM])
    assert all(not i["feature"] for i in r["items"])


@pytest.mark.parametrize(
    "checks",
    [[], [opinion(), opinion()], [dict(opinion(), id=7)], [dict(opinion(), url="invalid")]],
)
def test_invalid_verification_does_not_create_plan(checks):
    with pytest.raises(ModelError):
        result([ATOM], checks)


def test_extra_capabilities_require_specific_evidence():
    assert (
        workshop.assess(
            "storage", [dict(step=k, local=0, session=0) for k in workshop.ARMS["storage"]]
        )[0]
        == "inconclusive"
    )
    assert (
        workshop.assess("partner", [dict(step=k, posted=True) for k in workshop.ARMS["partner"]])[0]
        == "inconclusive"
    )
    assert (
        workshop.assess("partner", [dict(step=k, posted=False) for k in workshop.ARMS["partner"]])[
            0
        ]
        == "inconclusive"
    )


def test_limit_warns_when_only_early_fragments_were_cited():
    notice = NOTICE + " Another topic." * 29
    review = result([ATOM] * 24, text=notice)
    assert "fragment 1 of 31" in review["limitations"][-1]
