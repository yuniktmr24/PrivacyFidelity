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
def local_server(batch):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(
            uvicorn.Config(
                create_app(batch, port), log_level="error", access_log=False, proxy_headers=False
            )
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


@pytest.mark.browser
def test_all_cases_through_browser(tmp_path):
    batch = Session(tmp_path, scripted=True)
    key = (batch.private / "key.json").read_bytes()
    with local_server(batch) as origin, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(18000)
        page.goto(origin)
        for i, trial in enumerate(batch.trials.values()):
            page.locator(f'nav [data-index="{i}"]').click()
            page.locator("#start input").check()
            page.locator("#start button").click()
            page.locator("#decide").wait_for()
            assert not page.locator("#view").get_by_text("PrivacyFidelity", exact=True).count()
            assert "finding" not in trial.public()["attempts"][0]
            # Act from visible observations. Compare to the private key only after the run.
            before = trial.captures[0]
            assert before.received == before.sent and before.status in (200, 503)
            extras = set(before.sent) - {"email"}
            verdict = (
                "inconclusive"
                if before.status != 200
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
                    if revision < len(extras):
                        assert trial.stage == "repair"
                page.locator("#sign").wait_for()
                assert not trial.public()["verified"]
                with page.expect_popup() as opened:
                    page.locator("#sign a").click()
                shop = opened.value
                shop.locator("#book").click()
                with shop.expect_response(lambda r: r.url.endswith("/receipt")) as receipt:
                    shop.locator("#send").click()
                assert receipt.value.status == 200
                assert receipt.value.headers["x-receipt-fields"] == "email"
                assert list(receipt.value.request.post_data_json) == ["email"]
                shop.close()
                page.locator("#sign [value=confirmed]").check()
                page.locator("#sign button").click()
                page.get_by_text("Fix verified", exact=True).wait_for()
                assert trial.public()["verified"] and len(trial.manual) == 1
                assert trial.captures[-1].run_id != before.run_id
                assert trial.versions[-1].mapping == ("email",)
            else:
                page.get_by_text("Finding recorded", exact=True).wait_for()
                assert not trial.public()["verified"]
            assert trial.stage == "done"
        assert page.locator("#counter").inner_text() == "6 of 6"
        page.reload()
        page.get_by_text("Download completed review").wait_for()
        with page.expect_download() as download:
            page.locator("header a").click()
        raw = download.value.path().read_bytes()
        assert raw == (batch.directory / "review.json").read_bytes()
        assert json.loads(raw)["mode"] == "scripted_test"
        assert not any(value.encode() in raw for value in SAMPLE.values())
        assert b"fixture_mode" not in raw and b"matches_design" not in raw
        assert hashlib.sha256(key).hexdigest() == json.loads(raw)["key_sha256"]
        assert key == (batch.private / "key.json").read_bytes()
        scores = json.loads((batch.private / "comparison.json").read_bytes())["decisions"]
        assert len(scores) == 6 and sum(s["verified_after_change"] for s in scores.values()) == 3
        assert all(
            s["reviewer_matches_design"] and s["tool_matches_design"] for s in scores.values()
        )
        browser.close()
