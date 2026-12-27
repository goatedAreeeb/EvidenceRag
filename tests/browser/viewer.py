"""Exercise the real fixture server with a local Chromium session in CI."""

import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

URL = "http://127.0.0.1:18765"
CLAIM = "Sensors measured snow depth and wind above the tree line."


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
    with subprocess.Popen(
        [sys.executable, "-m", "evidencerag.api", "--dataset", "fixture"]
    ) as server:
        try:
            for _ in range(90):
                if server.poll() is not None:
                    raise RuntimeError("Fixture server stopped")
                try:
                    with urllib.request.urlopen(URL + "/ready", timeout=2) as response:
                        assert json.load(response)["corpus_id"] == "fixture"
                    break
                except OSError:
                    time.sleep(1)
            else:
                raise TimeoutError("Fixture server did not start")
            exercise()
        finally:
            server.terminate()
