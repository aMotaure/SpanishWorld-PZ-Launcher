from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
shot = root / "tests" / "launcher-1100x700.png"
errors = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1100, "height": 700})
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.goto("http://127.0.0.1:8765/ui/index.html")
    page.wait_for_load_state("networkidle")
    page.locator("#enter-launcher").click()
    page.wait_for_timeout(600)
    assert page.locator("#main-action").is_visible()
    assert page.locator(".spec").count() == 4
    assert page.locator(".social").count() == 4
    page.screenshot(path=str(shot))

    page.locator("#main-action").click()
    page.wait_for_selector(".timeline")
    assert page.locator(".timeline li").count() == 8
    page.wait_for_selector(".collection", timeout=5000)
    page.locator(".collection-actions .primary-small").click()
    page.wait_for_timeout(800)

    page.locator('[data-view="repair"]').click()
    page.locator(".repair-start .neon-cta").click()
    page.wait_for_selector(".report-card", timeout=5000)
    assert page.locator(".report-card").count() == 3

    page.locator('[data-view="support"]').click()
    page.locator(".support-copy .neon-cta").click()
    page.wait_for_selector(".file-list")
    assert page.locator(".file-list div").count() == 3
    assert not errors, errors
    browser.close()

print(f"e2e.py: flows passed; screenshot={shot}")
