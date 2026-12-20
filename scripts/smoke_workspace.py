"""Test the installed app from outside the project with synthetic data only."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


def exercise(url, proof):
    origin = url.split("/?")[0]
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(chromium_sandbox=True)
        page = browser.new_page(viewport={"width": 1280, "height": 930})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(15000)

        def local(route):
            if urlsplit(route.request.url).hostname == "127.0.0.1":
                route.continue_()
            else:
                route.abort()

        page.route("http**://**/*", local)

        def fit():
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), page.url

        page.goto(url)
        expect(page.get_by_role("button", name="Run both versions")).to_be_visible()
        fit()
        if proof:
            page.screenshot(path=str(proof / "workspace.png"), full_page=True)
        for check in ["Cookie consent", "Global Privacy Control"]:
            page.get_by_role("button", name=check).click()
            page.get_by_role("button", name="Run both versions").click()
            expect(
                page.get_by_text("Both controls behaved as expected.", exact=False)
            ).to_be_visible(timeout=60000)
            with page.expect_download() as event:
                page.get_by_role("button", name="Download Planted fault JSON").click()
            report = json.loads(event.value.path().read_text())
            finding = report["findings"][0] if "findings" in report else report["finding"]
            assert finding["verdict"] == "contradicted"
            print(check, "+ report download passed", flush=True)
        page.get_by_role("button", name="Try example").click()
        expect(page.get_by_text("Other marker detected", exact=False)).to_be_visible()
        page.locator('input[type="file"]').set_input_files(
            {"name": "invalid.json", "mimeType": "application/json", "buffer": b"{}"}
        )
        expect(page.get_by_text("Choose a complete desktop-probe JSON file.")).to_be_visible()
        page.get_by_role("button", name="Try example").click()
        expect(page.get_by_text("Other marker detected", exact=False)).to_be_visible()
        if proof:
            page.screenshot(path=str(proof / "check.png"), full_page=True)
        page.set_viewport_size({"width": 375, "height": 810})
        fit()
        if proof:
            page.screenshot(path=str(proof / "mobile.png"), full_page=True)
        for path, selector in [
            ("/", "#website-url"),
            ("/samples/evaluation/", "#cases button"),
            ("/samples/evaluation/full-policy/", "#app h1"),
            ("/?mode=agent", "h1"),
        ]:
            page.goto(origin + path)
            expect(page.locator(selector).first).to_be_visible()
            fit()
            if path == "/":
                page.get_by_role("button", name="Try synthetic sample").click()
                page.get_by_role("button", name="Analyze policy", exact=True).click()
                expect(page.locator(".candidate-card").first).to_be_visible()
            link = page.get_by_role("navigation", name="Workspace").get_by_role(
                "link", name="Test lab"
            )
            if link.get_attribute("target") == "_blank":
                with page.expect_popup() as popup:
                    link.click()
                other = popup.value
                expect(other.get_by_role("button", name="Run both versions")).to_be_visible()
                other.close()
                expect(page.locator(".candidate-card").first).to_be_visible()
            else:
                link.click()
                expect(page.get_by_role("button", name="Run both versions")).to_be_visible()
            print("Opened", path, "and returned to the test lab", flush=True)
        browser.close()
    assert not errors, errors
    print("Workspace smoke test passed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", type=Path)
    proof = parser.parse_args().screenshots
    if proof:
        proof.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ)
        env.pop("OPENAI_API_KEY", None)
        env.pop("PYTHONPATH", None)
        process = subprocess.Popen(
            [sys.executable, "-B", "-m", "privacyfidelity", "start", "--no-open"],
            stdout=subprocess.PIPE,
            env=env,
            cwd=tmp,
            text=True,
        )
        try:
            url = process.stdout.readline().strip().split(" ", 1)[-1]
            assert url.startswith("http://127.0.0.1:"), url
            for _ in range(120):
                try:
                    with urlopen(url, timeout=1) as resp:
                        assert resp.status == 200
                    break
                except OSError:
                    time.sleep(0.05)
            else:
                raise RuntimeError("App failed to start")
            exercise(url, proof)
        finally:
            process.terminate()
            try:
                process.wait(6)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
