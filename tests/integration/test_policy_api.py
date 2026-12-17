import time

import pytest
from fastapi.testclient import TestClient
from privacyfidelity.policy_api import create_app

TEXT = "We collect your email address to send receipts. We do not sell personal information."


@pytest.fixture
def client():
    with TestClient(create_app(testing=True)) as client:
        yield client


def headers(client):
    response = client.get('/v1/session')
    assert response.status_code == 200
    return {'X-PF-CSRF': response.json()['csrf_token']}


def wait(client, job_id):
    for _ in range(100):
        job = client.get('/v1/jobs/' + job_id).json()
        if job['status'] in ('completed', 'failed'):
            return job
        time.sleep(.01)
    pytest.fail('Local analysis did not finish')


def test_paste_scan_export_and_delete(client):
    auth = headers(client)
    response = client.post('/v1/policy-scans', json={'text': TEXT}, headers=auth)
    assert response.status_code == 202
    jid = response.json()['id']
    assert wait(client, jid)['status'] == 'completed'
    report = client.get('/v1/reports/' + jid).json()
    assert report['policy_analysis_only'] is True
    assert report['provenance'] == 'rules-baseline-v1'
    assert report['commitments']
    for item in report['commitments']:
        span = item['source_span']
        assert report['document']['normalized_text'][span['start']:span['end']] == span['exact_text']
    for format in ('json', 'html'):
        export = client.get(f'/v1/reports/{jid}/export?format={format}')
        assert export.status_code == 200
        assert export.headers['content-disposition'].startswith('attachment;')
    assert client.delete('/v1/jobs/' + jid, headers=auth).status_code == 204
    assert client.get('/v1/reports/' + jid).status_code == 404


def test_private_results_are_session_scoped(client):
    auth = headers(client)
    jid = client.post('/v1/policy-scans', json={'text': TEXT}, headers=auth).json()['id']
    wait(client, jid)
    client.cookies.clear()
    headers(client)
    assert client.get('/v1/jobs/' + jid).status_code == 404
    assert client.get('/v1/reports/' + jid).status_code == 404


def test_csrf_and_cross_origin_requests_rejected(client):
    auth = headers(client)
    assert client.post('/v1/policy-scans', json={'text': TEXT}).status_code == 403
    assert client.post('/v1/policy-scans', json={'text': TEXT}, headers={**auth, 'Origin':'https://evil.example'}).status_code == 403
    assert client.get('/v1/session', headers={'Sec-Fetch-Site':'cross-site'}).status_code == 403
    assert client.get('/v1/session', headers={'Host':'evil.example'}).status_code == 400


@pytest.mark.parametrize('payload', [{}, {'text':''}, {'url':'https://example.com','text':TEXT},
                                     {'text':TEXT,'execute':'bad'}, {'text':'x'*100001}])
def test_invalid_inputs_fail_without_echo(client, payload):
    response = client.post('/v1/policy-scans', json=payload, headers=headers(client))
    assert response.status_code == 422
    assert 'input' not in response.json()


def test_payload_limit_and_runtime_gate(client):
    auth = headers(client)
    assert client.post('/v1/policy-scans', content='x'*160001,
                       headers={**auth,'Content-Type':'application/json'}).status_code == 413
    assert client.post('/v1/runtime-scans', json={}, headers=auth).status_code == 403


def test_url_retrieval_is_wired_without_external_network(client, monkeypatch):
    from privacyfidelity import policy_fetch, policy_rules

    calls = []

    def fetch(url, direct_policy):
        calls.append((url, direct_policy))
        return policy_rules.snapshot_from_text(TEXT)

    monkeypatch.setattr(policy_fetch, 'fetch_policy', fetch)
    jid = client.post('/v1/policy-scans', json={'url':'https://example.com/privacy','direct_policy':True},
                      headers=headers(client)).json()['id']
    assert wait(client, jid)['status'] == 'completed'
    assert calls == [('https://example.com/privacy', True)]


def test_retrieval_failure_is_actionable(client, monkeypatch):
    from privacyfidelity import policy_fetch

    def fetch(*_):
        raise policy_fetch.PolicyFetchError('No readable policy found. Paste the policy text.')

    monkeypatch.setattr(policy_fetch, 'fetch_policy', fetch)
    jid = client.post('/v1/policy-scans', json={'url':'https://example.com'}, headers=headers(client)).json()['id']
    result = wait(client, jid)
    assert result['status'] == 'failed'
    assert 'Paste' in result['error']
    assert client.get('/v1/reports/' + jid).status_code == 409


def test_job_limit_and_expiration(client):
    from privacyfidelity.policy_api import SESSION_TTL

    auth = headers(client)
    for _ in range(8):
        response = client.post('/v1/policy-scans', json={'text':TEXT}, headers=auth)
        assert response.status_code == 202
        wait(client,response.json()['id'])
    assert client.post('/v1/policy-scans', json={'text':TEXT}, headers=auth).status_code == 429
    store = client.app.state.store
    for session in store.sessions.values():
        session.created -= SESSION_TTL+1
    assert client.get('/v1/jobs/anything').status_code == 401
    assert not store.jobs


def test_ollama_selection_provenance_and_export(client, monkeypatch):
    from privacyfidelity import policy_model as model

    from tests.unit.test_policy_model import install_fake

    calls = install_fake(monkeypatch)
    jid = client.post('/v1/policy-scans',json={'text':TEXT,'provider':'ollama'},
                      headers=headers(client)).json()['id']
    assert wait(client,jid)['status'] == 'completed'
    report = client.get('/v1/reports/'+jid).json()
    assert report['provenance'] == 'ollama-extraction-v1'
    assert report['model_run']['model'] == model.MODEL
    assert 'Local Ollama' in client.get(f'/v1/reports/{jid}/export?format=html').text
    assert any(call[0] == '/api/chat' for call in calls)


def test_ollama_failure_never_falls_back(client, monkeypatch):
    from privacyfidelity import policy_model as model

    def fail(*args):
        raise model.ModelError('Local model unavailable. Start Ollama.')
    monkeypatch.setattr(model,'analyze_with_model',fail)
    jid = client.post('/v1/policy-scans',json={'text':TEXT,'provider':'ollama'},
                      headers=headers(client)).json()['id']
    job = wait(client,jid)
    assert job['status'] == 'failed'
    assert 'Start Ollama' in job['error']
    assert client.get('/v1/reports/'+jid).status_code == 409


def test_provider_status_and_untrusted_provider_configuration(client, monkeypatch):
    from privacyfidelity import policy_model as model

    monkeypatch.setattr(model,'model_status',lambda:{'available':False,'model':model.MODEL,
                                                   'detail':'Install local model.'})
    assert client.get('/v1/providers').json()['ollama']['available'] is False
    for extra in [{'provider':'cloud'},{'provider':'ollama','model':'arbitrary'},
                  {'provider':'ollama','base_url':'http://evil.example'}]:
        assert client.post('/v1/policy-scans',json={'text':TEXT,**extra},
                           headers=headers(client)).status_code == 422


def test_openai_requires_acknowledgement_before_fetch(client, monkeypatch):
    from privacyfidelity import policy_fetch
    def forbidden(*args, **kwargs):
        pytest.fail('Must reject before retrieval')
    monkeypatch.setattr(policy_fetch, 'fetch_policy', forbidden)
    result = client.post('/v1/policy-scans', json={'provider':'openai', 'url':'https://example.com'},
                         headers=headers(client))
    assert result.status_code == 422


def test_openai_selection_export_and_no_key_disclosure(client, monkeypatch, tmp_path):
    from privacyfidelity import openai_config as config

    from tests.unit.test_openai import fake_request
    from tests.unit.test_policy_model import TEXT as MODEL_TEXT
    monkeypatch.setattr(config, 'PRIVATE', tmp_path / '.private')
    key = 'sk-test-not-a-real-key-12345678'
    monkeypatch.setenv('OPENAI_API_KEY', key)
    monkeypatch.setenv('PF_OPENAI_BUDGET_USD', '1')
    calls = fake_request(monkeypatch)
    status = client.get('/v1/providers')
    assert status.json()['openai']['available'] is True
    assert key not in status.text
    jid = client.post('/v1/policy-scans', json={'text':MODEL_TEXT, 'provider':'openai',
                      'allow_external':True}, headers=headers(client)).json()['id']
    assert wait(client, jid)['status'] == 'completed'
    report = client.get('/v1/reports/' + jid)
    assert report.json()['provenance'] == 'openai-extraction-v1'
    assert report.json()['model_run']['estimated_cost_usd'] == 0.0006
    assert key not in report.text
    export = client.get(f'/v1/reports/{jid}/export?format=html')
    assert 'OpenAI' in export.text and key not in export.text
    assert len(calls) == 1


def test_openai_failure_has_no_rules_fallback(client, monkeypatch):
    from privacyfidelity import policy_openai
    def fail(*args, **kwargs):
        raise policy_openai.ModelError('OpenAI quota or rate limit reached.')
    monkeypatch.setattr(policy_openai, 'analyze_with_openai', fail)
    jid = client.post('/v1/policy-scans', json={'text':TEXT, 'provider':'openai',
                     'allow_external':True}, headers=headers(client)).json()['id']
    assert wait(client, jid)['status'] == 'failed'
    assert client.get('/v1/reports/' + jid).status_code == 409
