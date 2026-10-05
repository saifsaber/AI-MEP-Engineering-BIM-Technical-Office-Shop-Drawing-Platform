"""Playwright browser smoke for the speculative integration branch.

Requires the pinned frontend dependencies plus Python Playwright/Chromium or an
equivalent reviewed runner. It is intentionally not claimed as executed yet.
"""
from __future__ import annotations

from playwright.sync_api import sync_playwright


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.goto("http://127.0.0.1:5173")
        page.wait_for_load_state("networkidle")

        page.get_by_label("Project ID").fill("project-demo")
        page.get_by_role("button", name="Open project").click()
        page.get_by_text("Demo Office").wait_for()

        assert page.get_by_text("DEMO_NON_REGULATORY").is_visible()
        assert page.get_by_text("input-audit").is_visible()

        page.get_by_role("button", name="Interface direction").click()
        assert page.locator("html").get_attribute("dir") == "rtl"

        page.screenshot(path="/tmp/mep-spec-t010.png", full_page=True)
        browser.close()


if __name__ == "__main__":
    main()
