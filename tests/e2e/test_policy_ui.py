"""Real Vue/API interaction. No external websites or models are contacted."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope='module')
def ui_server():
    assert (ROOT / 'packages/core/privacyfidelity/web/index.html').exists(), 'Build apps/web before UI tests'
    with socket.socket() as reserved:
        reserved.bind(('127.0.0.1', 0))
        port = reserved.getsockname()[1]
    process = subprocess.Popen([sys.executable, '-m', 'uvicorn',
                                'privacyfidelity.policy_api:create_app', '--factory',
                                '--host', '127.0.0.1', '--port', str(port), '--no-access-log',
                                '--log-level', 'error'], cwd=ROOT,
                               env={**os.environ, 'PYTHONPATH': str(ROOT / 'packages/core')})
    origin = f'http://127.0.0.1:{port}'
    try:
        for _ in range(100):
            try:
                if httpx.get(origin, timeout=.3, trust_env=False).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(.05)
        else:
            pytest.fail('UI server did not become ready')
        yield origin
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


@pytest.mark.browser
def test_policy_ui_sample_source_filter_export_delete(ui_server):
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page(viewport={'width':1440,'height':1000})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(ui_server)
        expect(page.get_by_label('Website or privacy policy URL')).to_be_visible()
        (ROOT/'artifacts').mkdir(exist_ok=True)
        page.screenshot(path=str(ROOT/'artifacts/policy-ui-home.png'),full_page=True)
        page.get_by_role('button',name='Try synthetic sample').click()
        page.get_by_role('button',name='Analyze policy',exact=True).click()
        expect(page.locator('#report-title')).to_be_visible(timeout=10000)
        assert page.locator('.candidate-card').count() >= 3
        page.locator('.source-quote').first.click()
        expect(page.locator('.source-text mark')).to_contain_text('advertising cookies')
        page.locator('#modality-filter').select_option('prohibit')
        expect(page.locator('.candidate-card')).to_have_count(1)
        expect(page.locator('.candidate-card')).to_contain_text('do not sell')
        page.locator('#modality-filter').select_option('')
        with page.expect_download() as download:
            page.get_by_role('button',name='JSON',exact=True).click()
        assert download.value.suggested_filename.endswith('.json')
        page.screenshot(path=str(ROOT/'artifacts/policy-ui-report.png'),full_page=True)
        page.get_by_role('button',name='Delete run & reset').click()
        expect(page.locator('#report-title')).to_have_count(0)
        assert errors == []
        browser.close()


@pytest.mark.browser
def test_url_private_address_blocked_and_mobile_layout(ui_server):
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page(viewport={'width':390,'height':844})
        page.goto(ui_server)
        page.locator('#website-url').fill('http://127.0.0.1/')
        page.get_by_role('button',name='Analyze policy',exact=True).click()
        expect(page.get_by_role('alert')).to_contain_text('publicly routable',timeout=10000)
        page.get_by_role('button',name='Paste the policy instead').click()
        expect(page.locator('#policy-text')).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        page.screenshot(path=str(ROOT/'artifacts/policy-ui-mobile.png'),full_page=True)
        browser.close()


@pytest.mark.browser
def test_model_readiness_refresh_and_input_limit(ui_server):
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page(viewport={'width':1440,'height':1000})
        available = [False]
        def status(route):
            route.fulfill(json={
                'rules':{'available':True,'model':None,'detail':'Rules baseline'},
                'ollama':{'available':available[0],'model':'qwen3:8b',
                          'detail':'Ready for synthetic test.' if available[0] else 'Install local model.'}})
        page.route('**/v1/providers',status)
        page.goto(ui_server)
        expect(page.locator('#model-status')).to_contain_text('Install local model.')
        expect(page.locator('#extraction-provider option[value="ollama"]')).to_be_disabled()
        available[0] = True
        page.get_by_role('button',name='Refresh model status').click()
        expect(page.locator('#model-status')).to_contain_text('Ready for synthetic test.')
        page.locator('#extraction-provider').select_option('ollama')
        page.get_by_role('button',name='Try synthetic sample').click()
        expect(page.locator('#provider-help')).to_contain_text('only to Ollama on this machine')
        page.locator('#policy-text').fill('🔒'*3001)
        expect(page.get_by_role('alert')).to_contain_text('UTF-8-byte limit')
        expect(page.get_by_role('button',name='Analyze policy',exact=True)).to_be_disabled()
        page.locator('#extraction-provider').select_option('rules')
        expect(page.get_by_role('button',name='Analyze policy',exact=True)).to_be_enabled()
        browser.close()


@pytest.mark.browser
def test_openai_acknowledgement_request_and_cost_report(ui_server):
    from privacyfidelity.contracts import digest
    from privacyfidelity.policy_contracts import ModelRun
    from privacyfidelity.policy_model import PROMPT_VERSION, SYSTEM_PROMPT, validate_extraction
    from privacyfidelity.policy_rules import snapshot_from_text

    from tests.unit.test_openai import response
    from tests.unit.test_policy_model import TEXT
    run = ModelRun(provider='openai', model='gpt-5.4-mini-2026-03-17', model_digest=None,
                   runtime_version='responses-api-v1', prompt_version=PROMPT_VERSION,
                   prompt_sha256=digest(SYSTEM_PROMPT), context_tokens=None, seed=None,
                   temperature=None, input_characters=len(TEXT), elapsed_seconds=.1,
                   input_tokens=200, output_tokens=100, estimated_cost_usd=.0006,
                   pricing_version='test-fixture')
    report = validate_extraction(snapshot_from_text(TEXT), response()['output'][0]['content'][0]['text'], run)
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page()
        errors, requests = [], []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.route('**/v1/providers', lambda route: route.fulfill(json={
            'rules':{'available':True, 'model':None, 'detail':'Rules'},
            'ollama':{'available':False, 'model':'qwen3:8b', 'detail':'Unavailable'},
            'openai':{'available':True, 'model':'gpt-5.4-mini', 'models':['gpt-5.4-mini','gpt-5.4'],
                      'detail':'Fixture only', 'budget_limit_usd':1, 'budget_reserved_usd':0}}))
        def submit(route):
            requests.append(route.request.post_data_json)
            route.fulfill(status=202, json={'id':'fixture', 'status':'queued', 'phase':'Queued'})
        page.route('**/v1/policy-scans', submit)
        page.route('**/v1/jobs/fixture', lambda route: route.fulfill(json={
            'id':'fixture', 'status':'completed', 'phase':'Completed', 'report_id':'fixture'}))
        page.route('**/v1/reports/fixture', lambda route: route.fulfill(json=report.model_dump(mode='json')))
        page.goto(ui_server)
        page.locator('#extraction-provider').select_option('openai')
        page.get_by_role('button', name='Try synthetic sample').click()
        page.locator('#policy-text').fill('x'*13000)
        button = page.get_by_role('button', name='Analyze policy', exact=True)
        expect(button).to_be_disabled()
        page.locator('#openai-model').select_option('gpt-5.4')
        page.locator('#allow-external').check()
        expect(button).to_be_enabled()
        page.locator('#policy-text').fill('🔒'*25001)
        expect(button).to_be_disabled()
        page.locator('#policy-text').fill(TEXT)
        expect(button).to_be_enabled()
        button.click()
        expect(page.locator('#report-title')).to_be_visible(timeout=10000)
        expect(page.locator('.metadata').first).to_contain_text('$0.000600')
        page.locator('.source-quote').first.click()
        expect(page.locator('.source-text mark')).to_have_text(TEXT)
        assert requests == [{'text':TEXT, 'direct_policy':False, 'provider':'openai',
                             'openai_model':'gpt-5.4', 'allow_external':True}]
        assert not errors
        browser.close()


@pytest.mark.browser
def test_human_review_edit_history_export_and_mobile(ui_server):
    import json

    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page(viewport={'width':390, 'height':844})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(ui_server)
        page.get_by_role('button', name='Try synthetic sample').click()
        page.locator('#policy-text').fill('We collect your email address.')
        page.get_by_role('button', name='Analyze policy', exact=True).click()
        card = page.locator('.candidate-card').first
        expect(card).to_be_visible(timeout=10000)
        expect(card).to_contain_text('Extracted policy statement')
        expect(card).to_contain_text('Behavior not tested')
        expect(card).to_contain_text('Declared practice')
        card.locator('.review-button').click()
        editor = card.locator('.review-editor')
        expect(page.locator('#modality-filter')).to_be_disabled()
        expect(page.get_by_role('button', name='Analyze policy', exact=True)).to_be_disabled()
        editor.get_by_label('Reviewer name or identifier').fill('Synthetic UI reviewer')
        editor.get_by_label('Decision', exact=True).select_option('corrected')
        editor.get_by_label('purpose', exact=True).fill('Send synthetic receipts')
        editor.get_by_label('Reason for this decision').fill('Synthetic review for workflow validation only.')
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        page.screenshot(path=str(ROOT / 'artifacts/review-editor-mobile.png'), full_page=True)
        editor.get_by_role('button', name='Save review', exact=True).click()
        expect(card.locator('.review-message')).to_contain_text('Review saved')
        expect(card.locator('.candidate-fields')).to_contain_text('Send synthetic receipts')
        expect(page.locator('#modality-filter')).to_be_enabled()
        card.locator('.review-button').click()
        editor.get_by_label('Decision', exact=True).select_option('excluded')
        editor.get_by_label('Reason for this decision').fill('Needs further review before tests.')
        editor.get_by_role('button', name='Save review', exact=True).click()
        expect(card).to_contain_text('Excluded')
        with page.expect_download() as download:
            page.get_by_role('button', name='JSON', exact=True).click()
        report = json.loads(Path(download.value.path()).read_text())
        assert report['commitments'][0]['purpose'] is None
        assert [e['decision'] for e in report['reviews']] == ['corrected', 'excluded']
        assert report['reviews'][0]['interpretation']['purpose'] == 'Send synthetic receipts'
        page.screenshot(path=str(ROOT / 'artifacts/review-report-mobile.png'), full_page=True)
        assert not errors
        browser.close()


@pytest.mark.browser
def test_review_conflict_keeps_draft_and_updates_history(ui_server):
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page(viewport={'width':1440,'height':1000})
        page.goto(ui_server)
        page.get_by_role('button', name='Try synthetic sample').click()
        page.locator('#policy-text').fill('We collect your email address.')
        with page.expect_response('**/v1/policy-scans') as created:
            page.get_by_role('button', name='Analyze policy', exact=True).click()
        jid = created.value.json()['id']
        card = page.locator('.candidate-card').first
        expect(card).to_be_visible(timeout=10000)
        card.locator('.review-button').click()
        editor = card.locator('.review-editor')
        editor.get_by_label('Reviewer name or identifier').fill('Draft reviewer')
        editor.get_by_label('Decision', exact=True).select_option('corrected')
        editor.get_by_label('purpose', exact=True).fill('My preserved draft')
        editor.get_by_label('Reason for this decision').fill('Comparing the newer interpretation.')
        original = page.request.get(f'{ui_server}/v1/reports/{jid}').json()['commitments'][0]
        token = page.request.get(f'{ui_server}/v1/session').json()['csrf_token']
        other = dict(original, purpose='Concurrent review')
        result = page.request.post(f'{ui_server}/v1/reports/{jid}/reviews',
                                   headers={'X-PF-CSRF':token}, data={
                                       'candidate_id':original['id'], 'expected_revision':0,
                                       'reviewer':'Other synthetic reviewer', 'note':'Concurrent synthetic edit.',
                                       'decision':'corrected', 'interpretation':other})
        assert result.status == 200
        editor.get_by_role('button', name='Save review', exact=True).click()
        expect(card.locator('.review-message')).to_contain_text('draft is preserved')
        expect(editor.get_by_label('purpose', exact=True)).to_have_value('My preserved draft')
        card.get_by_role('button', name='Reload latest review, keep my draft').click()
        expect(card.locator('.review-message')).to_contain_text('Latest review loaded')
        editor.get_by_role('button', name='Save review', exact=True).click()
        expect(card.locator('.review-message')).to_contain_text('Review saved')
        expect(card.get_by_text('Review history · 2 decisions', exact=True)).to_be_visible()
        latest = page.request.get(f'{ui_server}/v1/reports/{jid}').json()
        assert latest['reviews'][-1]['interpretation']['purpose'] == 'My preserved draft'
        assert latest['commitments'][0]['purpose'] is None
        page.screenshot(path=str(ROOT / 'artifacts/review-report-desktop.png'), full_page=True)
        browser.close()


@pytest.mark.browser
def test_partial_extraction_banner_and_model_error_guidance(ui_server):
    import json

    from privacyfidelity.policy_model import validate_extraction
    from privacyfidelity.policy_rules import snapshot_from_text

    from tests.unit.test_policy_model import TEXT, candidate, run_record

    report = validate_extraction(snapshot_from_text(TEXT), json.dumps({'commitments':[
        candidate(), candidate('Not in the source')]}), run_record())
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page()
        page.route('**/v1/policy-scans', lambda r: r.fulfill(status=202, json={
            'id':'fixture', 'status':'queued', 'phase':'Queued'}))
        page.route('**/v1/jobs/fixture', lambda r: r.fulfill(json={
            'id':'fixture', 'status':'completed', 'phase':'Completed', 'report_id':'fixture'}))
        page.route('**/v1/reports/fixture', lambda r: r.fulfill(json=report.model_dump(mode='json')))
        page.goto(ui_server)
        page.get_by_label('Website or privacy policy URL').fill('https://example.org/privacy')
        page.get_by_role('button', name='Analyze policy', exact=True).click()
        expect(page.locator('.report .error-box')).to_contain_text('retained 1 of 2')
        expect(page.locator('.candidate-card')).to_have_count(1)
        page.route('**/v1/jobs/fixture', lambda r: r.fulfill(json={
            'id':'fixture', 'status':'failed', 'phase':'Failed',
            'error':'No source-verified statements could be retained. Retry analysis or select the rules baseline.'}))
        page.get_by_role('button', name='Analyze policy', exact=True).click()
        expect(page.get_by_role('alert')).to_contain_text('No source-verified statements')
        expect(page.get_by_role('button', name='Paste the policy instead')).to_have_count(0)
        browser.close()


@pytest.mark.browser
def test_review_to_synthetic_consent_evidence(ui_server):
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page(viewport={'width':390, 'height':844})
        page.goto(ui_server)
        page.get_by_role('button', name='Try synthetic sample').click()
        page.get_by_role('button', name='Analyze policy', exact=True).click()
        card = page.locator('.candidate-card').filter(has_text='We use advertising cookies only after you consent.')
        expect(card).to_be_visible(timeout=10000)
        expect(card.locator('.test-planning')).to_contain_text('Awaiting human review')
        card.get_by_role('button', name='Review interpretation').click()
        card.get_by_label('Reviewer name or identifier').fill('Synthetic test reviewer')
        card.get_by_label('Reason for this decision').fill('Confirmed the sample consent condition.')
        card.get_by_role('button', name='Save review', exact=True).click()
        card.get_by_role('button', name='Preview consent test').click()
        expect(card.locator('.demo-plan')).to_be_visible()
        expect(card.get_by_role('button', name='Run synthetic consent test')).to_be_disabled()
        card.get_by_label('I understand this runs only').check()
        card.get_by_role('button', name='Run synthetic consent test').click()
        expect(card.locator('.demo-result')).to_contain_text('consistent under tested conditions', timeout=20000)
        expect(card.locator('.demo-result').first.locator('.contradiction-evidence')).to_have_count(0)
        card.get_by_label('App variant').select_option('fault')
        card.get_by_role('button', name='Run synthetic consent test').click()
        expect(card.locator('.demo-result')).to_have_count(1, timeout=20000)
        expect(card.locator('.demo-result').last).to_contain_text('contradicted')
        expect(card.locator('.demo-result').last).to_contain_text('3/3 arms')
        latest = card.locator('.demo-result').last
        expect(latest.locator('video')).to_have_count(3)
        latest.get_by_text('reject · browser recording', exact=True).click()
        video = latest.locator('video').nth(1)
        video.evaluate('(video) => video.load()')
        expect(video).to_have_js_property('readyState', 4, timeout=10000)
        video.evaluate('(video) => video.play()')
        assert video.evaluate('(video) => video.videoWidth') == 960
        assert video.evaluate('(video) => video.duration') >= 4
        with page.expect_download() as recording:
            latest.get_by_role('link', name='Download reject recording').click()
        assert recording.value.suggested_filename.endswith('.webm')
        card.locator('.demo-result').last.get_by_text('Phase evidence', exact=False).click()
        expect(card.locator('.demo-result').last).to_contain_text('pf_ad (advertising)')
        expect(card.locator('.demo-result').last.locator('.contradiction-evidence')).to_have_count(6)
        expect(card.locator('.demo-result').last.locator('.contradicting-cookie')).to_have_count(6)
        expect(card.locator('.demo-result').last.locator('.demo-observations li:not(.contradiction-evidence)')).to_have_count(2)
        with page.expect_download() as download:
            card.locator('.demo-result').last.get_by_role('link', name='Download synthetic evidence JSON').click()
        assert download.value.suggested_filename == 'privacyfidelity-synthetic-evidence.json'
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        page.screenshot(path=str(ROOT/'artifacts/consent-demo-mobile.png'), full_page=True)
        browser.close()


@pytest.mark.browser
def test_general_planning_without_cookie_controls(ui_server):
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page(viewport={'width':390,'height':844})
        page.goto(ui_server)
        page.get_by_role('button', name='Try synthetic sample').click()
        page.locator('#policy-text').fill('We collect email addresses.\nWe delete account data after 30 days.')
        page.get_by_role('button', name='Analyze policy', exact=True).click()
        expect(page.locator('.candidate-card')).to_have_count(2, timeout=10000)
        for card in page.locator('.candidate-card').all():
            card.get_by_role('button', name='Review interpretation').click()
            card.get_by_label('Reviewer name or identifier').fill('Planning fixture reviewer')
            card.get_by_label('Reason for this decision').fill('Reviewed statement scope.')
            card.get_by_role('button', name='Save review', exact=True).click()
            expect(card.locator('.capability')).to_have_count(1)
        expect(page.locator('.candidate-card').first.locator('.test-planning')).to_contain_text('Adapter not implemented')
        expect(page.locator('.candidate-card').last.locator('.test-planning')).to_contain_text('Additional evidence required')
        expect(page.get_by_role('button', name='Preview consent test')).to_have_count(0)
        with page.expect_download() as download:
            page.locator('.candidate-card').last.get_by_role('link', name='Download test plan JSON').click()
        assert download.value.suggested_filename == 'privacyfidelity-test-plan.json'
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('.candidate-card').last.screenshot(path=str(ROOT/'artifacts/general-test-planning.png'))
        browser.close()


@pytest.mark.browser
def test_collection_demo_both_variants_and_video(ui_server):
    import json

    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.browsers'))
    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page(viewport={'width':390,'height':844})
        page.goto(ui_server)
        page.get_by_role('button',name='Try collection sample').click()
        page.get_by_role('button',name='Analyze policy',exact=True).click()
        card = page.locator('.candidate-card')
        expect(card).to_have_count(1,timeout=10000)
        card.get_by_role('button',name='Review interpretation').click()
        card.get_by_label('Reviewer name or identifier').fill('Synthetic reviewer')
        card.get_by_label('Reason for this decision').fill('Confirmed the explicit email-only scope.')
        card.get_by_role('button',name='Save review',exact=True).click()
        card.get_by_role('button',name='Preview collection test').click()
        card.get_by_label('I understand this collection test').check()
        card.get_by_role('button',name='Run synthetic collection test',exact=True).click()
        expect(card.locator('.collection-result')).to_contain_text('consistent under tested conditions',timeout=20000)
        expect(card.locator('.field-evidence .unexpected')).to_have_count(0)
        card.get_by_label('Collection app variant').select_option('fault')
        card.get_by_role('button',name='Run synthetic collection test',exact=True).click()
        expect(card.locator('.collection-result')).to_contain_text('contradicted',timeout=20000)
        expect(card.locator('.collection-result')).to_have_count(1)
        expect(card.locator('.field-evidence .unexpected')).to_have_text('device_id · Contradiction evidence: outside email-only scope')
        card.get_by_text('Watch the receipt submission',exact=True).click()
        video = card.locator('video')
        video.evaluate('(v) => v.load()')
        expect(video).to_have_js_property('readyState',4,timeout=10000)
        assert video.evaluate('(v) => v.duration') >= 4
        with page.expect_download() as download:
            card.get_by_role('link',name='Download collection evidence JSON').click()
        result = json.loads(Path(download.value.path()).read_text())
        assert result['finding']['unexpected_fields'] == ['device_id']
        assert 'demo@example.test' not in json.dumps(result)
        assert 'synthetic-device-001' not in json.dumps(result)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        card.screenshot(path=str(ROOT/'artifacts/collection-demo-mobile.png'))
        browser.close()


@pytest.mark.browser
def test_local_model_pickers_and_key_clearing(ui_server):
    fake = 'sk-' + 'fictional-project-key-for-tests'
    choices = ['gpt-5.4-mini', 'gpt-5.4-nano', 'gpt-5.4']
    requests = []
    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page()
        page.set_default_timeout(6000)
        page.route('**/v1/providers', lambda r: r.fulfill(json={
            'ollama': {'available': False, 'model': 'qwen3:8b', 'detail': 'Fixture'},
            'openai': {'available': False, 'detail': 'Fixture', 'model': choices[0],
                       'models': choices, 'budget_limit_usd': 1, 'budget_reserved_usd': 0}}))

        def reject(route):
            requests.append(route.request.post_data_json)
            route.fulfill(status=422, json={'detail': 'Synthetic failure. No API call.'})

        page.route('**/v1/policy-scans', reject)
        page.route('**/full-policy/step', reject)
        for planner in (False, True):
            if planner:
                page.goto(ui_server + '/samples/evaluation/full-policy/')
                model, key, consent = '#planner-model', '#planner-key', '#planner-consent'
                button = page.locator('[data-step=extract]')
                expect(page.locator(key)).to_be_hidden()
            else:
                page.goto(ui_server)
                page.get_by_role('button', name='Try synthetic sample').click()
                page.locator('#extraction-provider').select_option('openai')
                model, key, consent = '#openai-model', '#openai-key', '#allow-external'
                button = page.get_by_role('button', name='Analyze policy', exact=True)
            field = page.locator(key)
            selection = page.locator(model)
            selection.select_option(choices[1])
            expect(field).to_have_attribute('type', 'password')
            expect(field).to_have_attribute('autocomplete', 'off')
            expect(button).to_be_disabled()
            field.fill(fake)
            expect(button).to_be_disabled()
            page.locator(consent).check()
            expect(button).to_be_enabled()
            selection.select_option(choices[2])
            expect(field).to_have_value('')
            expect(page.locator(consent)).not_to_be_checked()
            field.fill(fake)
            page.locator(consent).check()
            with page.expect_response(lambda r: r.status == 422):
                button.click()
            expect(field).to_have_value('')
            expect(page.locator(consent)).not_to_be_checked()
            expect(button).to_be_disabled()
            assert requests[-1]['openai_model'] == choices[2]
            assert requests[-1]['openai_key'] == fake and requests[-1]['allow_external']
            assert fake not in page.content()
            assert not page.evaluate('(key) => JSON.stringify([sessionStorage,localStorage]).includes(key)', fake)
        assert len(requests) == 2
        browser.close()


@pytest.mark.browser
def test_self_review_records_blockers_separately(ui_server):
    import json

    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page()
        page.set_default_timeout(6000)
        page.goto(ui_server + '/?mode=lab')
        page.get_by_role('link', name='Independent evaluation').click()
        expect(page.locator('#list button')).to_have_count(7)
        page.locator('#outcome').select_option('Finished')
        page.locator('#help').select_option('No help')
        page.locator('#list button').last.click()
        page.locator('#outcome').select_option('Blocked')
        page.reload()
        expect(page.locator('#number')).to_have_text('2 / 7')
        page.locator('header [data-open]').click()
        with page.expect_download() as info:
            page.locator('#download').click()
        report = json.loads(info.value.path().read_text())
        assert report['source'] == 'self-report'
        assert report['tasks'][0] == {'id': 'policy', 'outcome': 'Finished', 'assistance': 'No help'}
        assert report['tasks'][6]['outcome'] == 'Blocked'
        assert all(set(row) == {'id', 'outcome', 'assistance'} for row in report['tasks'])
        page.locator('#return').click()
        page.once('dialog', lambda dialog: dialog.accept())
        page.locator('#clear').click()
        expect(page.locator('#number')).to_have_text('0 / 7')
        browser.close()
