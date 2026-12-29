"""Exercise the real fixture server with a local Chromium session in CI."""

import argparse
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

URL = "http://127.0.0.1:18765"
CLAIM = "Sensors measured snow depth and wind above the tree line."


def check_outcomes(page: Page) -> None:
    expect(page.locator("#breakdown")).to_contain_text("83 answers out of 150")
    expect(page.locator(".joint strong")).to_have_text("23 · 27.7%")
    expect(page.locator(".label_only strong")).to_have_text("21 · 25.3%")
    expect(page.locator(".wrong strong")).to_have_text("39 · 47.0%")
    expect(page.locator("#breakdown")).to_contain_text("10 of the 33")
    expect(page.locator("#decision")).to_contain_text("64 of 150")
    expect(page.locator("#qualitySummary")).to_contain_text("103 correct abstentions")
    expect(page.locator("#qualityRows tr")).to_have_count(3)
    page.locator("#auditV1").press("Enter")
    expect(page.locator("#auditV1")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".joint strong")).to_have_text("2 · 22.2%")
    expect(page.locator("#breakdown")).to_contain_text("9 answers out of 150")
    page.locator("#auditV2").click()
    expect(page.locator(".joint strong")).to_have_text("23 · 27.7%")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def check_benchmarks() -> None:
    """Use the public dataset without uploading article text or query logs."""
    subprocess.run([sys.executable, "-m", "eval.preview"], check=True)
    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel="chrome")
        for width in (390, 1280):
            offline = browser.new_page(viewport={"width": width, "height": 900}, offline=True)
            errors = []
            requests = []
            offline.on("pageerror", lambda err, log=errors: log.append(str(err)))
            offline.on("request", lambda req, log=requests: log.append(req.url))
            path = Path("artifacts/EvidenceRAG.html").resolve().as_uri()
            offline.goto(path)
            expect(offline.locator("#state")).to_contain_text("Offline")
            expect(offline.locator("#workspace")).to_have_count(0)
            check_outcomes(offline)
            assert not errors and all(url == path for url in requests), (errors, requests)
            offline.screenshot(path=f"artifacts/viewer-audit-{width}.png", full_page=True)
            offline.close()
        page = browser.new_page(viewport={"width": 390, "height": 900})
        page.goto(URL)
        expect(page.locator("#state")).to_contain_text("Ready")
        expect(page.locator("#corpus")).to_contain_text("5,183")
        expect(page.locator("#limits")).to_be_visible()
        page.locator("#metrics").click()
        expect(page.locator("#quality")).to_be_visible()
        expect(page.locator("#comparisonRows tr")).to_have_count(2)
        expect(page.locator("#runs tbody tr")).to_have_count(8)
        expect(page.locator("#runs")).to_contain_text("84.6%")
        check_outcomes(page)
        page.screenshot(path="artifacts/viewer-benchmarks.png", full_page=True)
        page.locator("#explore").click()
        page.get_by_role("button", name="Check a claim").click()
        expect(page.locator("#methodNote")).to_contain_text("2 of 9", timeout=30000)
        expect(page.locator("#submit")).to_be_enabled()
        page.locator("#verifier").select_option("v2")
        expect(page.locator("#strategy")).to_be_disabled()
        page.get_by_role("button", name="Check a claim").click()
        expect(page.locator("#methodNote")).to_contain_text("23 of 83", timeout=30000)
        expect(page.locator("#submit")).to_be_enabled()
        page.get_by_role("button", name="Two hops").click()
        expect(page.locator("#cards .card")).to_have_count(2, timeout=30000)
        expect(page.locator("#methodNote")).to_contain_text("did not cover this setup")
        page.locator(".paper").first.click()
        expect(page.locator("#reader")).to_be_visible()
        page.keyboard.press("Escape")
        page.route("**/v1/experiments", lambda route: route.abort())
        page.locator("#metrics").click()
        expect(page.locator("#runs")).to_contain_text("Measurements unavailable")
        expect(page.locator("#quality")).to_be_hidden()
        expect(page.locator("#comparison")).to_be_hidden()
        page.unroute("**/v1/experiments")
        page.locator("#metrics").click()
        expect(page.locator("#comparison")).to_be_visible()
        browser.close()


def exercise() -> None:
    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel="chrome")
        for width in (1280, 390):
            page = browser.new_page(viewport={"width": width, "height": 900})
            errors = []
            page.on("pageerror", lambda err, collected=errors: collected.append(str(err)))
            page.goto(URL)
            expect(page.locator("#state")).to_contain_text("Ready")
            field = page.get_by_label("Claim or search query")
            field.fill(CLAIM)
            page.locator("#submit").press("Enter")
            expect(page.locator(".card .tag")).to_have_text("support")
            expect(page.locator(".cite")).to_contain_text(CLAIM)
            page.screenshot(path=f"artifacts/viewer-{width}.png", full_page=True)
            page.locator(".cite").press("Enter")
            expect(page.get_by_role("dialog").locator("mark")).to_have_text(CLAIM)
            expect(page.locator("#origin")).to_contain_text("SHA-256")
            page.keyboard.press("Escape")
            with page.expect_download() as event:
                page.locator("#download").click()
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "export.json"
                event.value.save_as(path)
                report = json.loads(path.read_bytes())
            assert report["claims"][0]["citations"][0]["quote"] == CLAIM
            assert report["trace"]["strategy"] == "hybrid"
            rating = page.locator(".reading select")
            rating.select_option("contradiction")
            with page.expect_download() as annotation:
                page.locator("#saveReviews").click()
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "ratings.json"
                annotation.value.save_as(path)
                saved = json.loads(path.read_bytes())
            cite = report["claims"][0]["citations"][0]
            assert saved["report_id"] == report["report_id"]
            assert saved["ratings"] == [
                {"citation_id": cite["citation_id"], "stance": "contradiction"}
            ]
            assert CLAIM not in json.dumps(saved)
            expect(page.locator(".card .tag")).to_have_text("support")
            rating.select_option("")
            expect(page.locator("#annotations")).to_be_hidden()
            page.locator("summary").click()
            expect(page.locator("#trace")).to_contain_text(report["models"]["nli"]["revision"])
            page.locator("#metrics").click()
            expect(page.locator("#runs")).to_contain_text("No saved comparison")
            page.locator("#explore").click()
            field.fill("Quasars emit radio waves.")
            page.locator("#submit").click()
            expect(page.locator(".card .tag")).to_have_text("insufficient")
            expect(page.locator(".cite")).to_have_count(0)
            field.fill("compare snow")
            page.locator("#submit").click()
            expect(page.get_by_role("status")).to_contain_text("Check the query")
            assert not errors, errors
            page.close()
        browser.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--dataset", choices=("fixture", "scifact"), default="fixture")
    dataset = cli.parse_args().dataset
    with subprocess.Popen(
        [sys.executable, "-m", "evidencerag.api", "--dataset", dataset]
    ) as server:
        try:
            for _ in range(90):
                if server.poll() is not None:
                    raise RuntimeError("Fixture server stopped")
                try:
                    with urllib.request.urlopen(URL + "/ready", timeout=2) as response:
                        assert json.load(response)["corpus_id"] == dataset
                    break
                except OSError:
                    time.sleep(1)
            else:
                raise TimeoutError("Fixture server did not start")
            if dataset == "scifact":
                check_benchmarks()
            else:
                exercise()
        finally:
            server.terminate()
