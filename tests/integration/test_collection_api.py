import pytest
from fastapi.testclient import TestClient
from privacyfidelity import policy_api
from privacyfidelity.collection_demo import STATEMENT, CollectionResult, assess

from tests.integration.test_policy_api import headers, wait
from tests.unit.test_collection_demo import evidence


@pytest.fixture
def demo():
    with TestClient(policy_api.create_app(testing=True)) as client:
        auth = headers(client)
        jid = client.post('/v1/policy-scans', json={'text':STATEMENT}, headers=auth).json()['id']
        assert wait(client,jid)['status'] == 'completed'
        candidate = client.get(f'/v1/reports/{jid}').json()['commitments'][0]
        review = dict(candidate_id=candidate['id'], expected_revision=0, reviewer='Fixture', note='Scope checked',
                      decision='confirmed', interpretation=candidate)
        base = f'/v1/reports/{jid}/candidates/{candidate["id"]}'
        yield client,auth,jid,base,review


def test_review_auth_revision_and_arbitrary_targets(demo):
    client,auth,jid,base,review = demo
    body = dict(expected_revision=1, fixture_mode='correct', acknowledge_synthetic=True)
    assert client.get(base+'/collection-preview').status_code == 422
    assert client.post(f'/v1/reports/{jid}/reviews',json=review,headers=auth).status_code == 200
    assert client.get(base+'/collection-preview').json()['allowed_fields'] == ['email']
    assert client.post(base+'/collection-demo',json=body).status_code == 403
    assert client.post(base+'/collection-demo',json={**body,'url':'https://example.org'},headers=auth).status_code == 422
    assert client.post(base+'/collection-demo',json={**body,'expected_revision':2},headers=auth).status_code == 409
    assert client.post(base+'/collection-demo',content='x'*2049,headers=auth).status_code == 413
    review.update(expected_revision=1,decision='excluded')
    client.post(f'/v1/reports/{jid}/reviews',json=review,headers=auth)
    assert client.get(base+'/collection-preview').status_code == 422
    client.cookies.clear()
    headers(client)
    assert client.get(base+'/collection-preview').status_code == 404


def test_results_replace_and_export_preserves_review_without_values(demo,monkeypatch):
    from uuid import uuid4
    client,auth,jid,base,review = demo
    client.post(f'/v1/reports/{jid}/reviews',json=review,headers=auth)
    def execute(plan, mode, video_root):
        ev = evidence(('device_id','email'))
        return CollectionResult(id=str(uuid4()),completed_at=plan.review.reviewed_at,fixture_mode=mode,
                                plan=plan,evidence=ev,finding=assess(ev))
    monkeypatch.setattr(policy_api,'execute_collection',execute)
    body = dict(expected_revision=1, fixture_mode='fault', acknowledge_synthetic=True)
    first = client.post(base+'/collection-demo',json=body,headers=auth).json()
    second = client.post(base+'/collection-demo',json=body,headers=auth).json()
    assert client.get(f'/v1/reports/{jid}/collection-results/{first["id"]}/export').status_code == 404
    export = client.get(f'/v1/reports/{jid}/collection-results/{second["id"]}/export')
    assert export.json()['plan']['review']['revision'] == 1
    assert export.json()['finding']['verdict'] == 'contradicted'
    assert 'demo@example.test' not in export.text
    assert len(client.get(f'/v1/reports/{jid}/collection-results').json()) == 1
    client.delete('/v1/jobs/'+jid,headers=auth)
    assert client.get(f'/v1/reports/{jid}/collection-results/{second["id"]}/export').status_code == 404
