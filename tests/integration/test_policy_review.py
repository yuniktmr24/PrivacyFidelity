"""Local review history must never overwrite the original extraction/evidence."""
import copy
import json

import pytest
from fastapi.testclient import TestClient
from privacyfidelity.policy_api import create_app
from privacyfidelity.policy_contracts import PolicyAnalysis
from pydantic import ValidationError

from tests.integration.test_policy_api import headers, wait


@pytest.fixture
def review_run():
    with TestClient(create_app(testing=True)) as client:
        auth = headers(client)
        jid = client.post('/v1/policy-scans', json={'text':'We collect your email address.'}, headers=auth).json()['id']
        assert wait(client, jid)['status'] == 'completed'
        report = client.get('/v1/reports/' + jid).json()
        candidate = report['commitments'][0]
        payload = {'candidate_id':candidate['id'], 'expected_revision':0, 'reviewer':'Local test reviewer',
                   'note':'Checked the source wording.', 'decision':'confirmed', 'interpretation':candidate}
        yield client, auth, jid, report, payload


def save(run, payload=None, auth=None):
    client, headers_, jid, _, original = run
    return client.post(f'/v1/reports/{jid}/reviews', json=payload or original,
                       headers=headers_ if auth is None else auth)


def test_confirm_correct_exclude_and_reconfirm_preserves_history(review_run):
    client, _, jid, original, payload = review_run
    confirmed = save(review_run).json()
    assert confirmed['commitments'] == original['commitments']
    assert confirmed['reviews'][0]['revision'] == 1
    assert confirmed['reviews'][0]['reviewed_at'].endswith('Z')
    corrected = copy.deepcopy(payload)
    corrected.update(expected_revision=1, decision='corrected', note='Narrowed collection condition.')
    corrected['interpretation']['condition'] = 'when the user registers'
    result = save(review_run, corrected)
    assert result.status_code == 200
    assert result.json()['commitments'] == original['commitments']
    assert result.json()['reviews'][0] == confirmed['reviews'][0]
    corrected.update(expected_revision=2, decision='excluded', note='Needs surrounding context.')
    assert save(review_run, corrected).status_code == 200
    corrected.update(expected_revision=3, decision='confirmed', note='Reviewed again with context.')
    report = save(review_run, corrected).json()
    assert [e['revision'] for e in report['reviews']] == [1, 2, 3, 4]
    assert [e['decision'] for e in report['reviews']] == ['confirmed','corrected','excluded','confirmed']
    assert report['policy_analysis_only'] is True
    for format in ['json', 'html']:
        export = client.get(f'/v1/reports/{jid}/export?format={format}')
        assert export.status_code == 200
        assert 'Narrowed collection condition.' in export.text
        assert 'Local test reviewer' in export.text
    PolicyAnalysis.model_validate_json(json.dumps(report))


@pytest.mark.parametrize('key,value', [('id','forged'),('source_document_id','forged'),
                                      ('source_span',{'start':0,'end':4,'exact_text':'fake'})])
def test_review_cannot_rewrite_source_or_identity(review_run, key, value):
    payload = copy.deepcopy(review_run[4])
    payload['decision'] = 'corrected'
    payload['interpretation'][key] = value
    assert save(review_run, payload).status_code == 422
    assert not review_run[0].get('/v1/reports/' + review_run[2]).json()['reviews']


def test_stale_revision_rejected_without_losing_history(review_run):
    assert save(review_run).status_code == 200
    assert save(review_run).status_code == 409
    assert len(review_run[0].get('/v1/reports/' + review_run[2]).json()['reviews']) == 1


@pytest.mark.parametrize('decision,change', [('corrected',False),('confirmed',True),('excluded',True)])
def test_review_decision_matches_edits(review_run, decision, change):
    payload = copy.deepcopy(review_run[4])
    payload['decision'] = decision
    if change:
        payload['interpretation']['modality'] = 'permit'
    assert save(review_run, payload).status_code == 422


@pytest.mark.parametrize('key,value', [('reviewer',' '),('note',''),('reviewer','x'*121),
                                      ('expected_revision',-1),('reviewed_at','2026-01-01')])
def test_bounded_review_input(review_run, key, value):
    payload = copy.deepcopy(review_run[4])
    payload[key] = value
    assert save(review_run, payload).status_code == 422


def test_review_session_csrf_and_runtime_boundary(review_run):
    client, auth, jid, _, _ = review_run
    assert save(review_run, auth={}).status_code == 403
    assert save(review_run).status_code == 200
    assert client.post('/v1/runtime-scans', json={}, headers=auth).status_code == 403
    client.cookies.clear()
    other_auth = headers(client)
    assert save(review_run, auth=other_auth).status_code == 404
    assert client.get(f'/v1/reports/{jid}/export').status_code == 404


def test_review_export_escapes_untrusted_edits(review_run):
    payload = copy.deepcopy(review_run[4])
    payload.update(decision='corrected', note='<script>alert(1)</script>')
    payload['interpretation']['purpose'] = '<img src=x onerror=alert(1)>'
    assert save(review_run, payload).status_code == 200
    html = review_run[0].get(f'/v1/reports/{review_run[2]}/export?format=html').text
    assert '<script>' not in html and '<img src=x' not in html
    assert '&lt;script&gt;' in html and '&lt;img' in html


def test_serialized_report_rejects_tampered_review(review_run):
    report = save(review_run).json()
    report['reviews'][0]['interpretation']['source_span']['exact_text'] = 'fake'
    with pytest.raises(ValidationError):
        PolicyAnalysis.model_validate_json(json.dumps(report))


def test_review_history_size_is_bounded(review_run):
    client, _, jid, _, payload = review_run
    report = save(review_run).json()
    prototype = report['reviews'][0]
    report['reviews'] = [dict(prototype, revision=i) for i in range(1, 201)]
    client.app.state.store.jobs[jid].report = PolicyAnalysis.model_validate_json(json.dumps(report))
    payload['expected_revision'] = 200
    assert save(review_run, payload).status_code == 429
