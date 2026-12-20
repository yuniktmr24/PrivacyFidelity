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
    feature="advertising",
    gate_entailed=True,
    scope_general=True,
    exception_or_conflict=False,
    withdrawal_entailed=True,
    reason="Both conditions are supported.",
)


def translate(rules, checks):
    replies = [dict(rules=rules)]
    if checks is not None:
        replies.append(dict(checks=checks))
    with patch.object(p, "infer_local", side_effect=fake_model(replies)):
        data, runs = p.translate(snapshot_from_text(TEXT))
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
    data, runs = translate([RULE], [CHECK])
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
    [dict(scope_general=False), dict(exception_or_conflict=True), dict(gate_entailed=False)],
)
def test_verification_veto(change):
    assert not translate([RULE], [dict(CHECK, **change)])[0][0]["ready"]


@pytest.mark.parametrize(
    "rule,check",
    [
        (dict(RULE, withdrawal_id=0), CHECK),
        (RULE, dict(CHECK, withdrawal_entailed=False)),
        (dict(RULE, feature="newsletter"), dict(CHECK, feature="newsletter")),
    ],
)
def test_no_invented_withdrawal(rule, check):
    data, _ = translate([rule], [check])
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
        ([RULE], []),
        ([RULE], [dict(CHECK, feature="partner")]),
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
