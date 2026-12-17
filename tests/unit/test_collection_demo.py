from datetime import UTC, datetime

import pytest
from privacyfidelity.collection_demo import (
    STATEMENT,
    CollectionEvidence,
    FieldObservation,
    assess,
    preview,
)
from privacyfidelity.policy_contracts import ReviewEvent
from privacyfidelity.policy_rules import analyze_policy, snapshot_from_text
from privacyfidelity.test_planning import plan_statement
from pydantic import ValidationError


def reviewed(text=STATEMENT):
    analysis = analyze_policy(snapshot_from_text(text))
    c = analysis.commitments[0]
    analysis.reviews.append(ReviewEvent(candidate_id=c.id, revision=1, reviewed_at=datetime.now(UTC),
                                      reviewer='Synthetic fixture', note='Reviewed explicit scope',
                                      decision='confirmed', interpretation=c))
    return analysis, c.id


def evidence(fields=('email',), **changes):
    o = FieldObservation.model_construct(id='test-submission', event_time=datetime.now(UTC),
                                        fields=list(fields), artifact_hash='0'*64)
    o = FieldObservation.model_validate({**o.model_dump(), 'artifact_hash':o.payload_hash()})
    return CollectionEvidence(run_id='test', observations=[o], workflow_complete=True,
                              response_status=200, failures=[], browser_version='fixture').model_copy(update=changes)


def test_exclusive_scope_and_review_required():
    analysis, cid = reviewed()
    assert preview(analysis,cid).allowed_fields == ['email']
    assert plan_statement(analysis,cid).capabilities[0].executable_adapter == 'synthetic-collection-v1'
    analysis.reviews.clear()
    with pytest.raises(ValueError):
        preview(analysis,cid)
    analysis, cid = reviewed('We collect your email address to send a receipt.')
    with pytest.raises(ValueError):
        preview(analysis,cid)
    assert plan_statement(analysis,cid).capabilities[0].executable_adapter is None


@pytest.mark.parametrize('fields,verdict', [(('email',),'consistent_under_tested_conditions'),
                                          (('device_id','email'),'contradicted')])
def test_oracle_uses_observed_fields_only(fields,verdict):
    result = assess(evidence(fields))
    assert result.verdict == verdict
    assert result.unexpected_fields == (['device_id'] if verdict == 'contradicted' else [])
    assert result.evidence_ids == ['test-submission']


@pytest.mark.parametrize('change', [{'workflow_complete':False}, {'response_status':None},
                                    {'observations':[]}, {'failures':['Capture failed']}])
def test_missing_or_failed_evidence_cannot_establish_consistency(change):
    assert assess(evidence(**change)).verdict == 'inconclusive'


def test_tampered_hash_is_rejected():
    item = evidence().model_dump()
    item['observations'][0]['fields'].append('device_id')
    with pytest.raises(ValidationError):
        CollectionEvidence.model_validate(item)


def test_missing_email_is_inconclusive_even_with_extra_field():
    assert assess(evidence(('device_id',))).verdict == 'inconclusive'
