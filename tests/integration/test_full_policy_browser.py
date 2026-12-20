"""Scripted exercise on the owned demo only. Contains scenario answers."""

import json
import socket
import threading
import time
from contextlib import contextmanager

import pytest
import uvicorn
from playwright.sync_api import sync_playwright
from privacyfidelity.evaluation.studio import SAMPLE
from privacyfidelity.policy_api import create_app


@contextmanager
def workspace():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(
            uvicorn.Config(create_app(), log_level="error", access_log=False, proxy_headers=False)
        )
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            for _ in range(150):
                if server.started:
                    break
                time.sleep(0.02)
            assert server.started
            yield f"http://127.0.0.1:{listener.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join(5)


@pytest.mark.browser
def test_full_policy_workflows(tmp_path, monkeypatch, studio_predictions):
    monkeypatch.chdir(tmp_path)
    with workspace() as origin, sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1190, "height": 900})
        page.set_default_timeout(17000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(origin)
        page.get_by_role("link", name="Full policy review").click()
        page.locator("[data-step=extract]").click()
        page.locator("form[data-action=run]").wait_for()
        page.reload()
        page.locator("form[data-action=run]").wait_for()
        assert page.locator(".queue").count() == 7
        assert not list((tmp_path / "artifacts").glob("evaluation/*"))

        def submit(action):
            page.locator(f'form[data-action="{action}"] button.primary').click()

        def act(name):
            page.locator(f'[data-step="{name}"]').click()

        for name, repair in (
            ("Receipt fields", "email"),
            ("Newsletter opt-in", None),
            ("Advertising consent", "accepted"),
            ("Consent withdrawal", "clear"),
        ):
            page.get_by_role("button", name=name).click()
            page.locator("form input[type=checkbox]").check()
            submit("run")
            page.locator("form[data-action=decide]").wait_for()
            assert not page.locator(".finding").count()
            if name == "Receipt fields":
                page.get_by_text("Network evidence", exact=True).click()
                assert "device_id" in page.locator("pre").inner_text()
                page.reload()
                page.locator("form[data-action=decide]").wait_for()
            verdict = "discrepancy" if repair else "consistent"
            page.locator(f'input[value="{verdict}"]').check()
            submit("decide")
            if repair:
                if name == "Receipt fields":
                    page.locator("form select").select_option("member")
                    submit("change")
                    page.get_by_text("Retest · Revision 1", exact=True).wait_for()
                    assert not page.locator('[data-step="verify"]').count()
                page.locator("form select").select_option(repair)
                submit("change")
            act("verify")
            page.locator('[value="confirmed"]').check()
            submit("confirm")
            page.locator("[data-next]").wait_for()
            assert "verified" in page.locator("#task h2").inner_text().lower()
        for name in ("Workshop reservations", "Service providers", "Records and retention"):
            page.get_by_role("button", name=name).click()
            assert not page.locator("form[data-action=run]").count()
            act("refer")
            page.locator("[data-next]").wait_for()
        page.locator("[data-next]").click()
        page.get_by_text("Review complete", exact=True).wait_for()
        with page.expect_download() as download:
            page.locator("#export").click()
        data = download.value.path().read_bytes()
        report = json.loads(data)
        assert report["summary"] == dict(
            extracted=7,
            testable=4,
            tested=4,
            initial_discrepancies=3,
            verified_fixes=3,
            verified_unchanged=1,
            follow_up=3,
            pending=0,
        )
        assert report["status"] == "complete"
        for i in report["items"]:
            if i["feature"]:
                runs = i["runs"]
                assert len({r["id"] for r in runs}) == len(runs)
                assert runs[-1]["phase"] == "verify" and runs[-1]["verdict"] == "consistent"
                assert runs[-1]["id"] == i["verification"]["run"]
                assert i["decision"]["run"] == runs[0]["id"]
                assert all(
                    "wire" not in r and "digest" not in r for run in runs for r in run["rows"]
                )
        assert not any(v.encode() in data for v in SAMPLE.values())
        folder = tmp_path / "artifacts" / "full-policy" / report["session"]
        assert data == (folder / "report.json").read_bytes()
        page.set_viewport_size({"width": 375, "height": 812})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("[data-open]").click()
        page.locator("#reset").click()
        page.locator("[data-step=extract]").wait_for()
        assert data == (folder / "report.json").read_bytes() and not errors
        rows, _ = studio_predictions
        rows[:] = [
            dict(
                rows[0],
                source_id=1,
                label="<img src=x>",
                reason="<img src=x>",
                probe="receipt",
                fit="uncertain",
            )
        ]
        page.locator('[data-source="custom"]').click()
        assert page.locator("[data-step=extract]").is_disabled()
        page.locator("#policy").fill("🔒 <img src=x> We store records for three months.")
        act("extract")
        page.locator('[data-step="refer"]').wait_for()
        assert "🔒 <img src=x>" in page.locator("blockquote").inner_text()
        assert "Test withheld" in page.locator(".reasoning").inner_text()
        assert not page.locator("img, form[data-action=run]").count()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        act("refer")
        page.locator("[data-next]").click()
        page.locator("[data-open]").click()
        page.locator("#reset").click()
        page.locator("[data-step=extract]").wait_for()
        rows.clear()
        act("extract")
        page.get_by_text("No commitments identified", exact=True).wait_for()
        assert not errors
        browser.close()


@pytest.mark.browser
@pytest.mark.parametrize("feature,fix", [("storage", "session"), ("partner", "accepted")])
def test_semantic_workflow_adapters(feature, fix):
    from privacyfidelity.evaluation import workshop

    original = workshop.observe(feature, workshop.DEFAULTS, "run")
    assert original["verdict"] == "discrepancy"
    corrected = workshop.observe(feature, {**workshop.DEFAULTS, feature: fix}, "verify")
    assert corrected["verdict"] == "consistent"
    if feature == "partner":
        assert [r["posted"] for r in corrected["rows"]] == [False, False, True]
        assert corrected["rows"][-1]["bytes_match"]
    else:
        assert [r["session"] for r in corrected["rows"]] == [0, 1, 1]


@pytest.mark.browser
def test_semantic_review_ui(monkeypatch, tmp_path):
    from privacyfidelity.evaluation import semantic
    from privacyfidelity.policy_contracts import ModelRun

    monkeypatch.chdir(tmp_path)

    def fake(doc, **kw):
        record = ModelRun(
            model="fixture",
            model_digest="0" * 64,
            runtime_version="unit",
            prompt_version=kw["version_id"],
            prompt_sha256="0" * 64,
            temperature=0.0,
            input_characters=len(doc.normalized_text),
            elapsed_seconds=0.1,
        )
        if kw["version_id"] == semantic.VERSION:
            return json.dumps(
                dict(
                    commitments=[
                        dict(
                            source_id=1,
                            actor="site",
                            action="store",
                            object="draft_text",
                            recipient="localStorage",
                            force="prohibit",
                            condition="always",
                            timing="unspecified",
                            action_text="save draft text",
                            condition_text="never",
                            timing_text="",
                            exceptions=[],
                            unresolved=False,
                        )
                    ]
                )
            ), record
        return json.dumps(
            dict(checks=[dict(id=1, verdict="entailed", reason="No draft storage.")])
        ), record

    monkeypatch.setattr(semantic, "infer_local", fake)
    with workspace() as origin, sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 375, "height": 812})
        page.set_default_timeout(12000)
        page.goto(origin + "/samples/evaluation/full-policy/")
        assert page.locator("#planner-mode").input_value() == "direct"
        page.locator("#planner-mode").select_option("semantic")
        assert "second pass" in page.locator("#mode-description").inner_text()
        page.locator('[data-source="custom"]').click()
        page.locator("#policy").fill("We never save draft text in localStorage.")
        page.locator('[data-step="extract"]').click()
        page.locator(".scope").wait_for()
        assert "localStorage" in page.locator(".scope").inner_text()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.locator("#task input[type=checkbox]").check()
        page.locator('form[data-action="run"] button.primary').click()
        page.get_by_text("Marker matches", exact=False).first.wait_for()
        with page.expect_download() as download:
            page.locator("#export").click()
        review = json.loads(download.value.path().read_bytes())
        assert review["planner"] == "semantic" and len(review["model_runs"]) == 2
        assert review["items"][0]["semantic"]["verification"]["verdict"] == "entailed"
        browser.close()


@pytest.mark.browser
def test_scoped_corroboration_ui(monkeypatch, tmp_path):
    from privacyfidelity.evaluation import scoped

    from tests.unit.test_scoped import FIRST, OK, SECOND, TEXT, fake_model

    monkeypatch.chdir(tmp_path)
    replies = [dict(commitments=[FIRST, SECOND]), dict(checks=[OK])]
    monkeypatch.setattr(scoped, "infer_local", fake_model(replies))
    with workspace() as origin, sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 375, "height": 840})
        page.set_default_timeout(12000)
        page.goto(origin + "/samples/evaluation/full-policy/")
        page.locator("#planner-mode").select_option("scoped")
        assert "exceptions" in page.locator("#mode-description").inner_text()
        page.locator('[data-source="custom"]').click()
        page.locator("#policy").fill(TEXT)
        page.locator('[data-step="extract"]').click()
        page.get_by_text("Related passages", exact=False).first.click()
        assert "§ 1" in page.locator("body").inner_text()
        assert "§ 2" in page.locator("body").inner_text()
        assert page.locator("form[data-action=run]").count() == 1
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        with page.expect_download() as download:
            page.locator("#export").click()
        saved = json.loads(download.value.path().read_bytes())
        assert saved["planner"] == "scoped" and len(saved["items"]) == 1
        assert saved["summary"]["testable"] == 1
        browser.close()


@pytest.mark.browser
@pytest.mark.parametrize("mode,expected", [("racc", 3), ("hybrid", 4)])
def test_compiled_browser_plan(monkeypatch, tmp_path, mode, expected):
    from privacyfidelity.evaluation import predicates

    from tests.unit.test_predicates import RULE, TEXT, fake_model, review_slots

    monkeypatch.chdir(tmp_path)
    replies = [dict(rules=[RULE]), review_slots()]
    monkeypatch.setattr(predicates, "infer_local", fake_model(replies))
    with workspace() as origin, sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 375, "height": 812})
        page.set_default_timeout(15000)
        page.goto(origin + "/samples/evaluation/full-policy/")
        page.locator("#planner-mode").select_option(mode)
        page.locator('[data-source="custom"]').click()
        page.locator("#policy").fill(TEXT)
        page.locator('[data-step="extract"]').click()
        page.locator(".rule-plan").wait_for()
        assert page.locator(".scenarios div").count() == expected
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_text("Independent pairs", exact=True).first.click()
        assert "Accept then withdraw" in page.locator(".rule-plan").inner_text()
        page.locator("#task input[type=checkbox]").check()
        page.locator('form[data-action="run"] button.primary').click()
        page.get_by_text("Marker cleared before reload", exact=False).first.wait_for()
        with page.expect_download() as download:
            page.locator("#export").click()
        saved = json.loads(download.value.path().read_bytes())
        item = saved["items"][0]
        assert item["logic"]["mode"] == mode
        assert item["logic"]["terms"][1]["source_id"] == 2
        assert len(item["runs"][0]["rows"]) == expected
        assert "verdict" not in item["runs"][0]
        browser.close()

@pytest.mark.browser
def test_offline_hybrid_exercise(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    with workspace() as origin, sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(10000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(origin + "/samples/evaluation/full-policy/")
        page.get_by_role("button", name="Open offline exercise").click()
        page.get_by_text("Prewritten practice rule", exact=True).wait_for()
        assert "Accept then withdraw" in page.locator(".rule-plan").inner_text()
        page.locator("#task input[type=checkbox]").check()
        page.locator('form[data-action="run"] button.primary').click()
        page.get_by_text("Marker cleared before reload", exact=False).first.wait_for()
        page.locator('[data-tab="report"]').click()
        with page.expect_download() as download:
            page.locator("#export").click()
        saved=json.loads(download.value.path().read_bytes())
        assert saved["model_run"] is None and saved["extractor"] == "authored-practice"
        assert "verdict" not in saved["items"][0]["runs"][0]
        assert not errors
        browser.close()
