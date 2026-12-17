"""Review-bound demo authorization, retained evidence and unsupported inputs."""
import pytest
from fastapi.testclient import TestClient
from privacyfidelity import consent_demo
from privacyfidelity.policy_api import create_app

from tests.integration.test_policy_api import headers, wait


@pytest.fixture
def demo():
    with TestClient(create_app(testing=True)) as client:
        auth = headers(client)
        jid = client.post('/v1/policy-scans', json={'text':consent_demo.SAMPLE_STATEMENT}, headers=auth).json()['id']
        assert wait(client, jid)['status'] == 'completed'
        report = client.get(f'/v1/reports/{jid}').json()
        c = report['commitments'][0]
        review = dict(candidate_id=c['id'], expected_revision=0, reviewer='Fixture reviewer',
                      note='Reviewed synthetic consent scope.', decision='confirmed', interpretation=c)
        base = f'/v1/reports/{jid}/candidates/{c["id"]}'
        yield client, auth, jid, base, review


def confirm(demo):
    client, auth, jid, _, review = demo
    assert client.post(f'/v1/reports/{jid}/reviews', json=review, headers=auth).status_code == 200


def request_data():
    return dict(expected_revision=1, fixture_mode='correct', acknowledge_synthetic=True)


def test_preview_requires_review_and_disallows_excluded(demo):
    client, auth, jid, base, review = demo
    assert client.get(base+'/consent-preview').status_code == 422
    confirm(demo)
    response = client.get(base+'/consent-preview')
    assert response.status_code == 200
    assert response.json()['target'] == 'bundled_synthetic_app'
    assert len(response.json()['experiments']) == 3
    review.update(expected_revision=1, decision='excluded')
    assert client.post(f'/v1/reports/{jid}/reviews', json=review, headers=auth).status_code == 200
    assert client.post(base+'/consent-demo', json=request_data(), headers=auth).status_code == 422


def test_stale_csrf_unknown_fields_and_session_are_rejected(demo):
    client, auth, _, base, _ = demo
    confirm(demo)
    assert client.post(base+'/consent-demo', json=request_data()).status_code == 403
    assert client.post(base+'/consent-demo', json={**request_data(), 'expected_revision':2}, headers=auth).status_code == 409
    for extra in [{'url':'https://example.org'}, {'fixture_mode':'public'}, {'acknowledge_synthetic':False}]:
        assert client.post(base+'/consent-demo', json={**request_data(), **extra}, headers=auth).status_code == 422
    assert client.post(base+'/consent-demo', content='x'*2049, headers=auth).status_code == 413
    client.cookies.clear()
    headers(client)
    assert client.get(base+'/consent-preview').status_code == 404
    assert client.post(base+'/consent-demo', json=request_data(), headers=headers(client)).status_code == 404


def test_failure_produces_inconclusive_export_and_replaces_previous_result(demo, monkeypatch):
    client, auth, jid, base, _ = demo
    confirm(demo)
    monkeypatch.setattr(consent_demo, 'run_fixture', lambda *args, **kwargs: ([], ['Fixture unavailable'], 'unavailable'))
    old_ids = []
    for _ in range(5):
        response = client.post(base+'/consent-demo', json=request_data(), headers=auth)
        assert response.status_code == 200
        result = response.json()
        assert result['assessment']['findings'][0]['verdict'] == 'inconclusive'
        old_ids.append(result['id'])
        assert result['plan']['review']['revision'] == 1
        assert result['plan']['source_policy']['normalized_text'] == consent_demo.SAMPLE_STATEMENT
    assert client.get(f'/v1/reports/{jid}/consent-results/{old_ids[0]}/export').status_code == 404
    exported = client.get(f'/v1/reports/{jid}/consent-results/{result["id"]}/export')
    assert exported.json() == result
    assert len(client.get(f'/v1/reports/{jid}/consent-results').json()) == 1
    client.delete('/v1/jobs/'+jid, headers=auth)
    assert client.get(f'/v1/reports/{jid}/consent-results/{result["id"]}/export').status_code == 404


def test_changed_meaning_and_busy_runtime_rejected(demo):
    client, auth, jid, base, review = demo
    confirm(demo)
    store = client.app.state.store
    store.demo_slot.acquire()
    try:
        assert client.post(base+'/consent-demo', json=request_data(), headers=auth).status_code == 429
    finally:
        store.demo_slot.release()
    review.update(expected_revision=1, decision='corrected')
    review['interpretation']['condition'] = 'at any time'
    assert client.post(f'/v1/reports/{jid}/reviews', json=review, headers=auth).status_code == 200
    assert client.get(base+'/consent-preview').status_code == 422


def test_recordings_are_owned_hashed_and_deleted(demo, monkeypatch):
    import hashlib

    client, auth, jid, base, _ = demo
    confirm(demo)
    def fake_run(*args, video_dir=None):
        (video_dir / 'no_action.webm').write_bytes(b'fixture-video')
        return [], ['Fixture unavailable'], 'unavailable'
    monkeypatch.setattr(consent_demo, 'run_fixture', fake_run)
    result = client.post(base+'/consent-demo', json=request_data(), headers=auth).json()
    assert result['videos'][0]['sha256'] == hashlib.sha256(b'fixture-video').hexdigest()
    url = f'/v1/reports/{jid}/consent-results/{result["id"]}/videos/no_action'
    assert client.get(url).content == b'fixture-video'
    assert client.get(url).headers['content-type'] == 'video/webm'
    assert client.get(url.replace('/no_action', '/reject')).status_code == 404
    cookie = client.cookies.get('pf_session')
    client.cookies.clear()
    headers(client)
    assert client.get(url).status_code == 404
    client.cookies.clear()
    client.cookies.set('pf_session', cookie)
    root = client.app.state.store.video_root / jid
    assert root.exists()
    replacement = client.post(base+'/consent-demo', json=request_data(), headers=auth)
    assert replacement.status_code == 200
    assert not (root / result['id']).exists()
    assert client.get(url).status_code == 404
    assert (root / replacement.json()['id'] / 'no_action.webm').exists()
    assert client.delete('/v1/jobs/'+jid, headers=auth).status_code == 204
    assert not root.exists()
    assert client.get(url).status_code == 404


def test_general_planning_export_is_session_scoped_and_revision_bound(demo):
    client, auth, jid, base, review = demo
    assert client.get(base+'/test-plan').json()['status'] == 'awaiting_review'
    confirm(demo)
    result = client.get(base+'/test-plan').json()
    assert result['status'] == 'synthetic_demo_available'
    assert result['review']['revision'] == 1
    assert client.get(base+'/test-plan?download=true').json() == result
    review.update(expected_revision=1, decision='excluded')
    client.post(f'/v1/reports/{jid}/reviews', json=review, headers=auth)
    assert client.get(base+'/test-plan').json()['status'] == 'excluded'
    client.cookies.clear()
    headers(client)
    assert client.get(base+'/test-plan').status_code == 404
