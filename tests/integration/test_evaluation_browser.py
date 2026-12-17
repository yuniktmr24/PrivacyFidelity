"""Scripted UI exercise only. Neither independent review nor a human performance measure."""

import hashlib
import json
import socket
import threading
import time
from contextlib import contextmanager

import pytest
import uvicorn
from playwright.sync_api import sync_playwright
from privacyfidelity.evaluation.server import create_app
from privacyfidelity.evaluation.session import Session
from privacyfidelity.evaluation.studio import SAMPLE


@contextmanager
def local_server(batch, *, integrated=False):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        if integrated:
            from privacyfidelity.policy_api import create_app as workspace

            app = workspace(evaluation_session=batch)
        else:
            app = create_app(batch, port)
        server = uvicorn.Server(
            uvicorn.Config(app, log_level="error", access_log=False, proxy_headers=False)
        )
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            for _ in range(150):
                if server.started:
                    break
                time.sleep(0.02)
            assert server.started
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            thread.join(5)


def inspect_panel(panel, body, status, acknowledged=True):
    panel.locator(".net-json").wait_for()
    assert json.loads(panel.locator(".net-json").text_content()) == json.loads(body)
    panel.locator(".net-mode").click()
    assert panel.locator(".net-json").text_content().encode() == body
    assert panel.locator(".net-status").text_content() == f"HTTP {status}"
    assert panel.locator(".net-issue").is_visible() == (status != 200 or not acknowledged)
    digest = hashlib.sha256(body).hexdigest()
    assert panel.locator(".net-client").text_content() == digest
    assert panel.locator(".net-server").text_content() == (
        digest if acknowledged else "Unavailable"
    )
    assert panel.locator(".net-names").text_content() == (
        ", ".join(sorted(json.loads(body))) if acknowledged else "Unavailable"
    )


@pytest.mark.browser
def test_restart_and_refresh_navigation(tmp_path):
    from privacyfidelity.evaluation.observe import Capture

    batch = Session(tmp_path, scripted=True)
    for trial in list(batch.trials.values())[:3]:
        trial.captures = [
            Capture("a" * 32, "2026-12-16T12:00:00Z", 0, "test", (), (), None, "missing")
        ]
        trial.decision = {"run": "a" * 32, "verdict": "inconclusive", "fields": []}
    batch.persist()
    saved = (batch.directory / "review.json").read_bytes()
    with local_server(batch) as origin, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(5000)
        page.goto(origin)
        page.locator('nav [data-index="3"][aria-current]').wait_for()
        page.locator('nav [data-index="0"]').click()
        page.reload()
        page.locator('nav [data-index="0"][aria-current]').wait_for()
        assert page.locator("#counter").inner_text() == "3 of 6"
        page.locator("#restart").click()
        page.keyboard.press("Escape")
        assert not page.locator("dialog").is_visible()
        page.locator("#restart").click()
        page.locator("#cancel-restart").click()
        assert page.locator("#counter").inner_text() == "3 of 6"
        page.locator('nav [data-index="3"]').click()
        page.set_viewport_size({"width": 375, "height": 812})
        page.locator("#restart").click()
        with page.expect_download() as download:
            page.locator("dialog a").click()
        assert download.value.path().read_bytes() == saved
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        with page.expect_response(lambda r: r.url.endswith("/restart")) as response:
            page.locator("#confirm-restart").click()
        fresh = response.value.json()
        page.locator('nav [data-index="0"][aria-current]').wait_for()
        assert page.locator("#counter").inner_text() == "0 of 6"
        assert fresh["session"] != batch.id and len(fresh["cases"]) == 6
        page.reload()
        page.locator("#start input").check()
        page.locator("#start button").click()
        page.locator("#decide").wait_for()
        assert (batch.directory / "review.json").read_bytes() == saved
        assert json.loads((tmp_path / fresh["session"] / "review.json").read_bytes())["cases"][0][
            "attempts"
        ]
        browser.close()


@pytest.mark.browser
def test_all_cases_through_browser(tmp_path):
    run_cases(tmp_path, integrated=False)


@pytest.mark.browser
def test_all_cases_in_workspace(tmp_path):
    run_cases(tmp_path, integrated=True)


def run_cases(tmp_path, *, integrated):
    batch = Session(tmp_path, scripted=True)
    key = (batch.private / "key.json").read_bytes()
    with local_server(batch, integrated=integrated) as origin, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(18000)
        page.goto(origin)
        path = "/samples/evaluation/" if integrated else "/"
        if integrated:
            page.get_by_role("link", name="Sample evaluation").click()
            page.wait_for_url(origin + path)
        assert page.get_by_role("navigation", name="Workspace").is_visible() == integrated
        for i, trial in enumerate(batch.trials.values()):
            page.locator(f'nav [data-index="{i}"]').click()
            page.locator("#start input").check()
            page.locator("#start button").click()
            page.locator("#decide").wait_for()
            assert not page.locator("#view").get_by_text("PrivacyFidelity", exact=True).count()
            assert "finding" not in trial.public()["attempts"][0]
            # Act from visible observations. Compare to the private key only after the run.
            before = trial.captures[0]
            assert before.trace is not None
            acknowledged = bool(before.received)
            inspect_panel(
                page.locator(".network").first, before.trace.body, before.status, acknowledged
            )
            assert (
                page.locator(".net-path").first.inner_text()
                == f"{path}studio/{trial.code}/0/receipt"
            )
            assert before.status in (200, 503)
            assert before.received == (before.sent if acknowledged else ())
            assert not page.get_by_text("Privacy finding", exact=True).count()
            transaction = "Failed" if before.status == 503 else "Succeeded"
            assert transaction in page.locator("dl").inner_text()
            extras = set(before.received) - {"email"}
            verdict = (
                "inconclusive"
                if not acknowledged
                else ("contradicted" if extras else "consistent_under_tested_conditions")
            )
            page.locator(f'#decide [value="{verdict}"]').check()
            for field in extras:
                page.locator(f'#decide [value="{field}"]').check()
            page.locator("#decide .primary").click()
            if verdict == "contradicted":
                for revision, field in enumerate(sorted(extras), 1):
                    page.locator(f'#repair [value="{field}"]').check()
                    page.locator("#repair button").click()
                    page.get_by_text(f"Revision {revision}", exact=False).first.wait_for()
                    current = trial.captures[-1]
                    inspect_panel(
                        page.locator(".network").first, current.trace.body, current.status
                    )
                    if revision < len(extras):
                        assert trial.stage == "repair"
                page.locator("#sign").wait_for()
                assert not trial.public()["verified"]
                with page.expect_popup() as opened:
                    page.locator("#sign a").click()
                shop = opened.value
                assert shop.url.startswith(f"{origin}{path}studio/{trial.code}/")
                shop.locator("#book").click()
                with shop.expect_response(lambda r: r.url.endswith("/receipt")) as receipt:
                    shop.locator("#send").click()
                assert receipt.value.status == before.status
                assert receipt.value.headers["x-receipt-fields"] == "email"
                assert list(receipt.value.request.post_data_json) == ["email"]
                inspect_panel(
                    shop.locator(".network"), receipt.value.request.post_data_buffer, before.status
                )
                shop.close()
                page.locator("#sign [value=confirmed]").check()
                page.locator("#sign button").click()
                page.get_by_text("Fix verified", exact=True).wait_for()
                assert trial.public()["verified"] and len(trial.manual) == 1
                assert trial.captures[-1].run_id != before.run_id
                assert trial.versions[-1].mapping == ("email",)
                history = (
                    page.locator("details")
                    .filter(has=page.get_by_text("Earlier runs", exact=False))
                    .first
                )
                history.locator("summary").first.click()
                inspect_panel(history.locator(".network").first, before.trace.body, before.status)
            else:
                page.get_by_text("Finding recorded", exact=True).wait_for()
                assert not trial.public()["verified"]
            assert trial.stage == "done"
            assert trial.public()["attempts"][0]["finding"]["verdict"] == verdict
            assert trial.public()["attempts"][0]["transaction_status"] == transaction.lower()
            assert trial.public()["attempts"][0]["receipt_verified"] == acknowledged
            assert page.get_by_text("Privacy finding", exact=True).first.is_visible()
        matrix = {
            (c.captures[0].status, c.captures[0].finding().verdict) for c in batch.trials.values()
        }
        assert matrix == {
            (200, "consistent_under_tested_conditions"),
            (200, "contradicted"),
            (200, "inconclusive"),
            (503, "consistent_under_tested_conditions"),
            (503, "contradicted"),
        }
        assert page.locator("#counter").inner_text() == "6 of 6"
        page.reload()
        page.get_by_text("Download completed review").wait_for()
        with page.expect_download() as download:
            page.get_by_role("link", name="Export review", exact=True).click()
        raw = download.value.path().read_bytes()
        assert raw == (batch.directory / "review.json").read_bytes()
        assert json.loads(raw)["mode"] == "scripted_test"
        assert not any(value.encode() in raw for value in SAMPLE.values())
        assert b"fixture_mode" not in raw and b"matches_design" not in raw
        assert hashlib.sha256(key).hexdigest() == json.loads(raw)["key_sha256"]
        assert key == (batch.private / "key.json").read_bytes()
        scores = json.loads((batch.private / "comparison.json").read_bytes())["decisions"]
        assert len(scores) == 6 and sum(s["verified_after_change"] for s in scores.values()) == 3
        assert all(s["transaction_matches_design"] for s in scores.values())
        assert any(
            s["transaction_status"] == "failed" and s["verified_after_change"]
            for s in scores.values()
        )
        assert all(
            s["reviewer_matches_design"] and s["tool_matches_design"] for s in scores.values()
        )
        browser.close()


@pytest.mark.browser
def test_sample_navigation_keeps_policy_and_review_separate(tmp_path):
    batch = Session(tmp_path, scripted=True)
    saved = (batch.directory / "review.json").read_bytes()
    with local_server(batch, integrated=True) as origin, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 375, "height": 812})
        page.set_default_timeout(5000)
        page.goto(origin + "/samples/evaluation")
        page.locator("#start").wait_for()
        assert page.url == origin + "/samples/evaluation/"
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.locator('#cases [data-index="3"]').click()
        page.get_by_role("link", name="Policy analysis").click()
        page.get_by_role("link", name="Sample evaluation").click()
        page.locator('#cases [data-index="3"][aria-current]').wait_for()
        page.get_by_role("link", name="Policy analysis").click()
        page.get_by_role("button", name="Try synthetic sample").click()
        policy = page.locator("textarea").first.input_value()
        assert policy and page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        with page.expect_popup() as opened:
            page.get_by_role("link", name="Sample evaluation").click()
        review = opened.value
        review.locator("#restart").click()
        with review.expect_response(origin + "/samples/evaluation/restart") as response:
            review.locator("#confirm-restart").click()
        assert response.value.json()["session"] != batch.id
        assert (batch.directory / "review.json").read_bytes() == saved
        assert page.url == origin + "/" and page.locator("textarea").first.input_value() == policy
        browser.close()


@pytest.mark.browser
def test_agent_navigation_and_local_file(tmp_path, monkeypatch):
    """Test the integration with simulated decisions. No Ollama process needed."""
    from privacyfidelity import browser_agent, policy_model
    from privacyfidelity.policy_contracts import ModelRun

    def predict(document, *, schema, prompt, payload, version_id):
        request = json.loads(payload)
        if "available" in request:
            option = next(
                n for n, a in request["available"].items() if a["op"] == "test"
            )
            data = {"action": int(option)}
        else:
            data = {"field": "note", "storage": "localStorage"}
        return json.dumps(data), ModelRun(
            model="mock", model_digest="a" * 64, runtime_version="test", prompt_version=version_id,
            prompt_sha256="b" * 64, temperature=0, input_characters=len(payload), elapsed_seconds=0,
        )

    monkeypatch.setattr(browser_agent, "infer_local", predict)
    monkeypatch.setattr(policy_model, "model_status", lambda: {"available": True, "model": "mock"})
    batch = Session(tmp_path, scripted=True)
    original = (batch.directory / "review.json").read_bytes()
    with local_server(batch, integrated=True) as origin, sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 375, "height": 850})
        page.goto(origin)
        page.get_by_role("button", name="Try synthetic sample").click()
        draft = page.locator("textarea").first.input_value()
        with page.expect_popup() as popup:
            page.get_by_role("link", name="Browser agent").click()
        test = popup.value
        test.get_by_role("button", name="Local HTML").click()
        test.locator("#html").set_input_files({
            "name": "fixture.html", "mimeType": "text/html",
            "buffer": b'<label>Note<input oninput="localStorage.note=this.value"></label>',
        })
        policy = "We never store a note in localStorage."
        test.locator("#promise").fill(policy)
        run = test.get_by_role("button", name="Start exploration")
        assert run.is_disabled()
        test.get_by_role("checkbox").check()
        with test.expect_response(origin + "/v1/browser-agent"):
            run.click()
        test.get_by_text("Potential discrepancy reproduced").wait_for(timeout=15000)
        test.reload()
        test.get_by_text("Potential discrepancy reproduced").wait_for()
        assert test.locator("#promise").input_value() == policy
        assert test.locator("#html").is_visible()
        assert test.get_by_role("button", name="Start new run").is_disabled()
        assert test.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert draft == page.locator("textarea").first.input_value()
        assert (batch.directory / "review.json").read_bytes() == original
        browser.close()
