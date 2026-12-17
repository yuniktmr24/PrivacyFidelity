from datetime import UTC, datetime

import pytest
from privacyfidelity.policy_contracts import ReviewEvent
from privacyfidelity.policy_rules import analyze_policy, snapshot_from_text
from privacyfidelity.test_planning import plan_statement


def reviewed(action='collect', **changes):
    analysis = analyze_policy(snapshot_from_text('We collect email addresses.'))
    original = analysis.commitments[0]
    interpretation = original.model_copy(update={'action':action, **changes})
    analysis.reviews.append(ReviewEvent(candidate_id=original.id, revision=1, reviewed_at=datetime.now(UTC),
                                       reviewer='Fixture reviewer', note='Synthetic planning fixture',
                                       decision='corrected', interpretation=interpretation))
    return analysis, original.id


@pytest.mark.parametrize('action,family,status', [
    ('collect','collection','adapter_not_implemented'), ('share','sharing','adapter_not_implemented'),
    ('sell','sharing','adapter_not_implemented'), ('withdraw consent','withdrawal','adapter_not_implemented'),
    ('delete','deletion','additional_evidence_required'), ('retain','retention','additional_evidence_required'),
    ('encrypt','other','unsupported'),
])
def test_capability_routes_without_executable_actions(action, family, status):
    analysis, cid = reviewed(action)
    result = plan_statement(analysis, cid)
    assert result.capabilities[0].family == family
    assert result.capabilities[0].status == status
    assert result.capabilities[0].executable_adapter is None
    assert result.status == 'planning_only'
    assert result.source_policy == analysis.document


def test_conditions_exceptions_timing_and_uncertainty_preserved():
    analysis, cid = reviewed('share', modality='prohibit', condition='unless you consent',
                            exceptions=['legal obligation'], temporal_constraints=['after consent'],
                            unresolved_references=['Section 4'])
    result = plan_statement(analysis, cid)
    assert result.status == 'needs_interpretation_review'
    assert result.conditions == ['unless you consent']
    assert result.exceptions == ['legal obligation']
    assert result.timing == ['after consent']
    assert result.review.interpretation.modality == 'prohibit'
    assert {c.family for c in result.capabilities} == {'sharing','consent'}
    assert all(c.executable_adapter is None for c in result.capabilities)


def test_review_gates_and_latest_revision():
    analysis, cid = reviewed()
    analysis.reviews.clear()
    assert plan_statement(analysis, cid).status == 'awaiting_review'
    analysis, cid = reviewed()
    analysis.reviews.append(analysis.reviews[0].model_copy(update={'revision':2, 'decision':'excluded'}))
    result = plan_statement(analysis, cid)
    assert result.status == 'excluded' and result.capabilities == []
    with pytest.raises(ValueError):
        plan_statement(analysis, 'missing')


def test_exact_fixture_gets_adapter_but_general_consent_does_not():
    analysis = analyze_policy(snapshot_from_text('We use advertising cookies only after you consent.'))
    c = analysis.commitments[0]
    analysis.reviews.append(ReviewEvent(candidate_id=c.id, revision=1, reviewed_at=datetime.now(UTC),
                                      reviewer='Fixture', note='Confirmed', decision='confirmed', interpretation=c))
    assert plan_statement(analysis,c.id).capabilities[0].executable_adapter == 'synthetic-consent-v1'
    analysis, cid = reviewed('use', condition='only after consent', data_categories=['advertising cookies'])
    result = plan_statement(analysis,cid)
    assert result.capabilities[0].family == 'consent'
    assert result.capabilities[0].executable_adapter is None
