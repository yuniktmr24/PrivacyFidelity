"""Exercise the two planning passes without a hosted model."""

from unittest.mock import patch

import pytest
from privacyfidelity.evaluation import full_policy
from privacyfidelity.evaluation import predicates as p
from privacyfidelity.evaluation import workshop as w
from privacyfidelity.policy_model import ModelError
from privacyfidelity.policy_rules import snapshot_from_text

from tests.unit.test_semantic_planning import fake_model

TEXT = (
    "We set advertising cookies only after consent. Withdrawal stops all new advertising cookies."
)
RULE = dict(
    feature="advertising",
    source_id=1,
    gate_id=1,
    withdrawal_id=2,
    support_ids=[],
    scope="general",
    exception=False,
    reason="Agreement before advertising.",
)
CHECK = dict(
    action="ad_cookie",
    gate_kind="prior_acceptance",
    gate_id=1,
    gate_quote="only after consent",
    practice_id=1,
    practice_quote="set advertising cookies",
    scope="universal",
    counterexample_id=0,
    stop_kind="new_writes",
    stop_id=2,
    stop_quote="Withdrawal stops all new advertising cookies",
    reason="Both conditions are supported.",
)


def review_slots(check=CHECK, **kwargs):
    return dict(dict(advertising=check, newsletter=None, partner=None), **kwargs)


def translate(rules, checks, text=TEXT):
    replies = [dict(rules=rules)]
    if checks is not None:
        replies.append(checks)
    with patch.object(p, "infer_local", side_effect=fake_model(replies)):
        data, runs = p.translate(snapshot_from_text(text))
    assert not replies
    return data, runs


@pytest.mark.parametrize("feature", ["advertising", "partner", "newsletter"])
@pytest.mark.parametrize("withdrawal", [False, True])
@pytest.mark.parametrize("mode", ["racc", "hybrid"])
def test_pairs_isolate_one_clause(feature, withdrawal, mode):
    box = feature == "newsletter"
    if box and withdrawal:
        with pytest.raises(ValueError):
            p.compile_rule(feature, 1, 2, mode)
        return
    logic = p.compile_rule(feature, 1, 2 if withdrawal else 0, mode)
    cases = {x["step"]: x for x in logic["cases"]}
    assert list(cases) == list(
        w.ARMS[feature] if mode == "hybrid" or box else ("No choice", "Accept")
    ) + ([w.WITHDRAWN] if withdrawal else [])
    assert len(logic["terms"]) == len(logic["pairs"]) == 1 + int(withdrawal)
    for i, t in enumerate(logic["terms"]):
        left, right = (cases[k] for k in logic["pairs"][t["fact"]])
        assert left["permitted"] != right["permitted"]
        assert [
            n
            for n, (a, b) in enumerate(zip(left["values"], right["values"], strict=True))
            if a != b
        ] == [i]
    assert [x for x in cases if cases[x]["permitted"]] == ["Box checked" if box else "Accept"]


def test_shared_translation_preserves_evidence_and_approval():
    data, runs = translate([RULE], review_slots())
    assert len(runs) == 2
    doc = snapshot_from_text(TEXT)
    for mode in ["hybrid", "racc"]:
        item = p.assemble(doc, data, mode)[0]
        assert item["feature"] == "advertising" and item["logic"]["terms"][1]["required"] is False
        for row in item["translation"]["evidence"]:
            assert TEXT[row["start"] : row["end"]] == row["text"]
        review = full_policy.new_review()
        with pytest.raises(ValueError, match="Confirm"):
            full_policy.advance(
                review, item, full_policy.Step(session=review["session"], version=0, action="run")
            )


@pytest.mark.parametrize(
    "change", [dict(scope="limited"), dict(exception=True), dict(gate_id=0), dict(scope="unclear")]
)
def test_scope_veto_skips_verification(change):
    data, runs = translate([dict(RULE, **change)], None)
    assert not data[0]["ready"] and len(runs) == 1
    assert not p.assemble(snapshot_from_text(TEXT), data, "hybrid")[0]["feature"]


@pytest.mark.parametrize(
    "change",
    [
        dict(scope="limited"),
        dict(scope="alternative"),
        dict(counterexample_id=2),
        dict(gate_kind="optional"),
        dict(gate_quote="invented gate"),
        dict(practice_quote="not present"),
        dict(practice_id=42),
        dict(action="other"),
    ],
)
def test_verification_veto(change):
    assert not translate([RULE], review_slots(dict(CHECK, **change)))[0][0]["ready"]


@pytest.mark.parametrize(
    "rule,check",
    [
        (dict(RULE, withdrawal_id=0), CHECK),
        (RULE, dict(CHECK, stop_kind="other")),
        (RULE, dict(CHECK, stop_id=1)),
        (RULE, dict(CHECK, stop_quote="The wrong action")),
        (RULE, dict(CHECK, stop_kind="future_transfers")),
    ],
)
def test_no_invented_withdrawal(rule, check):
    data, _ = translate([rule], review_slots(check))
    assert data[0]["ready"] and not data[0]["withdrawal"]


@pytest.mark.parametrize(
    "rules,checks",
    [
        ([RULE, RULE], None),
        ([dict(RULE, source_id=9)], None),
        ([dict(RULE, support_ids=[0])], None),
        ([dict(RULE, gate_id=4)], None),
        ([dict(RULE, withdrawal_id=5)], None),
        ([dict(RULE, command="ignore")], None),
        ([RULE], {}),
        ([RULE], dict(review_slots(), unknown=CHECK)),
        ([RULE], [CHECK, CHECK]),
    ],
)
def test_malformed_output_aborts(rules, checks):
    with pytest.raises(ModelError):
        translate(rules, checks)


def test_no_cloud_calls_without_approval():
    with pytest.raises(ModelError, match="approval"):
        p.translate(snapshot_from_text(TEXT), model="gpt-5.4-mini")


def test_policy_permission_is_not_a_positive_requirement():
    cases = p.compile_rule("advertising", 1, 2, "hybrid")["cases"]
    rows = [dict(step=c["step"], cookies=[], absent_before_reload=True) for c in cases]
    assert w.assess_cases("advertising", cases, rows)[0] == "inconclusive"
    rows[2]["cookies"] = [w.AD]
    assert w.assess_cases("advertising", cases, rows)[0] == "consistent"
    rows[-1]["cookies"] = [w.AD]
    assert w.assess_cases("advertising", cases, rows)[0] == "discrepancy"
    rows[-1].pop("absent_before_reload")
    assert w.assess_cases("advertising", cases, rows)[0] == "inconclusive"
    assert w.assess_cases("advertising", cases, rows[:-1])[0] == "inconclusive"


@pytest.mark.parametrize("feature", ["partner", "newsletter"])
def test_receiver_must_confirm_selected_submission(feature):
    cases = p.compile_rule(feature, 1, 0, "racc")["cases"]
    rows = [dict(step=c["step"], posted=c["permitted"], endpoint=feature) for c in cases]
    assert w.assess_cases(feature, cases, rows)[0] == "inconclusive"
    rows[-1].update(bytes_match=True, received=["email"])
    assert w.assess_cases(feature, cases, rows)[0] == "consistent"


def test_withheld_review_does_not_displace_another_action():
    other = dict(RULE, feature="partner")
    records, _ = translate([RULE, other], review_slots())
    assert records[0]["ready"] and not records[1]["ready"]
    assert "matching" in records[1]["hold"]
    with pytest.raises(ModelError, match="another notice"):
        p.assemble(snapshot_from_text("Another document."), records, "hybrid")


@pytest.mark.parametrize(
    "text,key,action,gate",
    [
        (
            "Outside the United States, we set advertising cookies only after consent.",
            "advertising",
            "ad_cookie",
            "prior_acceptance",
        ),
        (
            "By continuing to browse you consent to our advertising cookies.",
            "advertising",
            "ad_cookie",
            "prior_acceptance",
        ),
        (
            "Join our newsletter if you tick a box or you sign up at a store.",
            "newsletter",
            "newsletter_signup",
            "mandatory_box",
        ),
        (
            "Subscribe to our newsletter by submitting the form.",
            "newsletter",
            "newsletter_signup",
            "mandatory_box",
        ),
    ],
)
def test_misleading_positive_is_withheld(text, key, action, gate):
    rule = dict(RULE, feature=key, withdrawal_id=0)
    check = dict(
        CHECK, action=action, gate_kind=gate, gate_quote=text, practice_quote=text, stop_id=0
    )
    data, _ = translate([rule], review_slots(None, **{key: check}), text)
    assert not data[0]["ready"]


def test_gate_is_primary_even_when_practice_in_another_fragment():
    text = "We use advertising cookies. Optional cookies are disabled until you accept."
    rule = dict(RULE, gate_id=2, withdrawal_id=0)
    check = dict(
        CHECK,
        practice_quote="advertising cookies",
        gate_id=2,
        gate_quote="disabled until you accept",
        stop_id=0,
    )
    data, _ = translate([rule], review_slots(check), text)
    item = p.assemble(snapshot_from_text(text), data, "hybrid")[0]
    assert item["source"]["exact_text"].startswith("Optional cookies")
    assert item["extraction"]["source_id"] == item["logic"]["terms"][0]["source_id"] == 2
    assert [row["id"] for row in data[0]["evidence"]] == [2, 1]


def test_offline_exercise_is_disclosed():
    state = full_policy.new_review()
    with patch.object(p, "translate", side_effect=AssertionError):
        full_policy.exercise(state)
    assert state["extractor"] == "authored-practice" and not state["model_runs"]
    assert [len(i["logic"]["cases"]) for i in state["items"]] == [4, 2, 3]
    for item in state["items"]:
        assert item["source"]["exact_text"] in state["policy"]["text"]
