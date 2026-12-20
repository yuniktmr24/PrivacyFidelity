"""Regression cases for multi-passage decisions with controlled model responses."""

from unittest.mock import patch

import pytest
from privacyfidelity.evaluation import full_policy, scoped
from privacyfidelity.policy_model import ModelError

from tests.unit.test_semantic_planning import ATOM, fake_model

TEXT = (
    "We place advertising cookies only after permission. "
    "We set advertising cookies only with approval. "
    "Support is available in Europe."
)
FIRST = dict(
    ATOM,
    support_ids=[],
    conflict_ids=[],
    action="write",
    object="advertising_cookie",
    condition="prior_consent",
    action_text="place advertising cookies",
    condition_text="only after permission",
    timing="unspecified",
    timing_text="",
    scope="general",
    scope_text="",
)
SECOND = dict(
    FIRST, source_id=2, action_text="set advertising cookies", condition_text="only with approval"
)
OK = dict(
    id=1,
    primary_id=2,
    verdict="entailed",
    scope="general",
    relation="agree",
    exception=False,
    timing="irrelevant",
    qualifying_ids=[],
    reason="Equivalent requirements.",
)


def review(atoms, check=None, text=TEXT):
    replies = [dict(commitments=atoms)]
    if check is not None:
        replies.append(dict(checks=[check]))
    r = full_policy.new_review()
    with patch.object(scoped, "infer_local", side_effect=fake_model(replies)):
        full_policy.extract(r, text, planner="scoped")
    assert not replies
    return r


def test_agreement_preserves_citations_but_offers_one_workflow():
    r = review([FIRST, SECOND], OK)
    (item,) = r["items"]
    assert item["feature"] == "advertising"
    assert item["extraction"]["source_id"] == 2
    assert len(item["semantic"]["evidence"]) == 2
    assert item["source"]["exact_text"] == TEXT.split(". ")[1] + "."
    assert len(r["model_runs"]) == 2


@pytest.mark.parametrize(
    "change",
    [
        dict(scope="region", scope_text="in Europe"),
        dict(scope="audience"),
        dict(condition="other"),
        dict(exceptions=["Support"]),
        dict(force="permit"),
        dict(force="prohibit"),
        dict(recipient="other"),
        dict(actor="other"),
        dict(unresolved=True),
        dict(condition_text="invented phrase"),
    ],
)
def test_restriction_cannot_be_discarded_by_merging(change):
    r = review([FIRST, dict(SECOND, **change)])
    assert len(r["model_runs"]) == 1
    assert all(not x["feature"] for x in r["items"])


@pytest.mark.parametrize(
    "change",
    [
        dict(exception=True),
        dict(scope="region"),
        dict(relation="conflict"),
        dict(relation="single"),
        dict(timing="unclear"),
        dict(verdict="unclear"),
    ],
)
def test_structured_veto_even_if_free_text_approves(change):
    r = review([FIRST, SECOND], dict(OK, qualifying_ids=[3], **change))
    (item,) = r["items"]
    assert not item["feature"]
    assert item["semantic"]["qualifications"][0]["id"] == 3


@pytest.mark.parametrize("change", [dict(primary_id=3), dict(qualifying_ids=[0]), dict(id=2)])
def test_review_requires_group_and_valid_evidence(change):
    with pytest.raises(ModelError):
        review([FIRST, SECOND], dict(OK, **change))


def test_session_end_quote_cannot_be_labeled_immediate():
    t = "If you revoke consent, we hide suggestions instantly and remove your analytics cookie when the session ends."
    atom = dict(
        ATOM,
        support_ids=[],
        conflict_ids=[],
        scope="general",
        scope_text="",
        action_text="remove your analytics cookie",
        condition_text="If you revoke consent",
        timing_text="when the session ends",
    )
    item = review([atom], text=t)["items"][0]
    assert not item["feature"] and "delay" in item["plan"]


def test_full_notice_cap_survives_grouping():
    r = review([FIRST, SECOND] * 12, OK)
    assert r["candidate_limit_reached"] and len(r["items"]) == 1
    assert "fragment 2 of 3" in r["limitations"][-1]


def test_no_hosted_calls_without_permission():
    r = full_policy.new_review()
    with pytest.raises(ModelError, match="approval"):
        full_policy.extract(r, TEXT, planner="scoped", model="gpt-5.4-mini")
    assert not r["items"]


def test_related_context_is_preserved_and_cannot_replace_primary():
    related = dict(FIRST, support_ids=[2, 3, 2], action="store")
    checked = dict(OK, primary_id=1, relation="single")
    item = review([related], checked)["items"][0]
    assert item["feature"] == "advertising"
    assert [p["id"] for p in item["semantic"]["evidence"][0]["supporting"]] == [2, 3]
    with pytest.raises(ModelError):
        review([related], dict(checked, primary_id=2))


@pytest.mark.parametrize("links", [dict(support_ids=[9]), dict(conflict_ids=[0])])
def test_related_source_out_of_range_fails_closed(links):
    with pytest.raises(ModelError):
        review([dict(FIRST, **links)])


def test_conflict_cannot_be_treated_as_support():
    item = review([dict(FIRST, support_ids=[2], conflict_ids=[2])])["items"][0]
    assert not item["feature"]
    assert item["semantic"]["evidence"][0]["conflicting"][0]["id"] == 2
    assert "incompatible" in item["plan"]
