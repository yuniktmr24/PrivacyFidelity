"""GPC oracle and review gating; no browser required."""
from datetime import UTC, datetime

import pytest
from privacyfidelity.gpc_demo import (
    STATEMENT,
    GpcArmObservation,
    GpcCookie,
    GpcEvidence,
    GpcPlan,
    assess,
    fixed_plan,
    preview,
)
from privacyfidelity.policy_contracts import ReviewEvent
from privacyfidelity.policy_rules import analyze_policy, snapshot_from_text
from pydantic import ValidationError


def reviewed(text=STATEMENT, decision='corrected', **changes):
    analysis = analyze_policy(snapshot_from_text(text))
    c = analysis.commitments[0]
    fields = dict(actor='we', action='share', data_categories=['personal information'],
                  modality='prohibit', condition='when a Global Privacy Control signal is received',
                  unresolved_references=[])
    fields.update(changes)
    interpretation = c.model_copy(update=fields)
    analysis.reviews.append(ReviewEvent(candidate_id=c.id, revision=1, reviewed_at=datetime.now(UTC),
                                        reviewer='Synthetic fixture', note='Reviewed GPC opt-out scope',
                                        decision=decision, interpretation=interpretation))
    return analysis, c.id


def observation(arm, header=None, visible=None, ad_requests=(), cookies=('pf_essential',), loaded=True):
    signal = arm == 'gpc_on'
    categories = {'pf_ad': 'advertising', 'pf_ad_srv': 'advertising', 'pf_essential': 'essential'}
    o = GpcArmObservation.model_construct(
        id=f'test-{arm}', arm=arm, event_time=datetime.now(UTC), page_loaded=loaded,
        signal_header_sent=signal if header is None else header,
        signal_visible_to_page=signal if visible is None else visible,
        advertising_requests=list(ad_requests),
        cookies=[GpcCookie(name=n, category=categories[n]) for n in cookies], artifact_hash='0' * 64)
    return GpcArmObservation.model_validate({**o.model_dump(), 'artifact_hash': o.payload_hash()})


ACTIVE = dict(ad_requests=['/ad-pixel'], cookies=['pf_ad', 'pf_ad_srv', 'pf_essential'])


def evidence(off=None, on=None, failures=()):
    return GpcEvidence(run_id='test', observations=[off or observation('gpc_off', **ACTIVE),
                                                    on or observation('gpc_on')],
                       failures=list(failures), browser_version='fixture')


def test_review_is_required_and_scope_is_exact():
    analysis, cid = reviewed()
    plan = preview(analysis, cid)
    assert plan.source == 'reviewed_analysis' and plan.arms == ['gpc_off', 'gpc_on']
    analysis.reviews.clear()
    with pytest.raises(ValueError):
        preview(analysis, cid)
    for change in (dict(modality='unknown'), dict(condition=None), dict(data_categories=['email address']),
                   dict(exceptions=['legal requirements'])):
        analysis, cid = reviewed(**change)
        with pytest.raises(ValueError):
            preview(analysis, cid)
    analysis, cid = reviewed(decision='excluded')
    with pytest.raises(ValueError):
        preview(analysis, cid)
    analysis, cid = reviewed('We honor Global Privacy Control signals as a request to opt out of the sharing of your personal information.')
    with pytest.raises(ValueError):
        preview(analysis, cid)


def test_plan_provenance_cannot_be_mixed():
    assert fixed_plan().source == 'fixed_synthetic_statement'
    with pytest.raises(ValidationError):
        GpcPlan(source='reviewed_analysis')
    with pytest.raises(ValidationError):
        GpcPlan(source='fixed_synthetic_statement', tested_statement='Something else.')


def test_contradiction_requires_activity_while_signal_verified():
    finding = assess(evidence(on=observation('gpc_on', **ACTIVE)))
    assert finding.verdict == 'contradicted'
    assert finding.activity_with_signal == ['request /ad-pixel', 'cookie pf_ad', 'cookie pf_ad_srv']
    assert finding.evidence_ids == ['test-gpc_off', 'test-gpc_on']


def test_consistent_needs_positive_control():
    assert assess(evidence()).verdict == 'consistent_under_tested_conditions'
    quiet = assess(evidence(off=observation('gpc_off')))
    assert quiet.verdict == 'inconclusive' and 'positive control' in quiet.explanation


@pytest.mark.parametrize('kwargs', [
    dict(on=observation('gpc_on', header=False)),
    dict(on=observation('gpc_on', visible=False)),
    dict(off=observation('gpc_off', header=True, **ACTIVE)),
    dict(on=observation('gpc_on', loaded=False)),
    dict(failures=['gpc_on: bounded fixture execution failed; details suppressed.']),
])
def test_unverified_signal_or_failures_are_inconclusive(kwargs):
    assert assess(evidence(**kwargs)).verdict == 'inconclusive'


def test_missing_arm_is_inconclusive():
    e = GpcEvidence(run_id='t', observations=[observation('gpc_on')], failures=[], browser_version='x')
    assert assess(e).verdict == 'inconclusive'


def test_evidence_hash_and_manifest_are_enforced():
    o = observation('gpc_off', **ACTIVE)
    with pytest.raises(ValidationError):
        GpcArmObservation.model_validate({**o.model_dump(), 'advertising_requests': []})
    with pytest.raises(ValidationError):
        GpcArmObservation.model_validate({**o.model_dump(),
                                          'cookies': [{'name': 'pf_ad', 'category': 'essential'}]})


def test_checked_in_schemas_match_models():
    import json
    from pathlib import Path

    from privacyfidelity.gpc_demo import GpcEvidence, GpcResult
    from privacyfidelity.gpc_pilot import PilotRun
    root = Path(__file__).parents[2] / 'packages/schemas'
    for folder, model in (('gpc-demo/v1.0.0', GpcPlan), ('gpc-demo/v1.0.0', GpcEvidence),
                          ('gpc-demo/v1.0.0', GpcResult), ('gpc-pilot/v2.0.0', PilotRun)):
        checked_in = json.loads((root / folder / f'{model.__name__}.json').read_text())
        assert checked_in == model.model_json_schema(), model.__name__
