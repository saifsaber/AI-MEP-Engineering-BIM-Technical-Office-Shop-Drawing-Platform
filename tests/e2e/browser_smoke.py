"""Playwright browser smoke for the speculative integration branch.

Requires the pinned frontend/API dependencies plus Playwright/Chromium.
It creates a real project through the speculative FastAPI candidate, then loads
that same durable project through the T-004 UI.
"""
from __future__ import annotations

import json
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright

API = "http://127.0.0.1:8000"
WEB = "http://127.0.0.1:5173"
TENANT = "tenant-demo"


def create_project() -> str:
    request = Request(
        f"{API}/projects",
        data=json.dumps({"name": "Browser Demo Office", "stage": "DESIGN"}).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Tenant-Id": TENANT,
        },
        method="POST",
    )
    with urlopen(request, timeout=5) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload["project_id"]


def main() -> None:
    project_id = create_project()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.goto(WEB)
        page.wait_for_load_state("networkidle")

        page.get_by_label("Project ID").fill(project_id)
        page.get_by_role("button", name="Open project").click()
        page.get_by_text("Browser Demo Office").wait_for()

        # T-003 currently owns project/jobs/import API only. Missing baseline/review
        # capabilities must fail closed rather than masquerade as a ready engineering gate.
        assert page.get_by_text("Blocked").is_visible()
        assert page.get_by_text("Capability unavailable").count() >= 1

        page.get_by_role("button", name="Interface direction").click()
        assert page.locator("html").get_attribute("dir") == "rtl"

        page.screenshot(path="/tmp/mep-spec-t010.png", full_page=True)
        browser.close()


if __name__ == "__main__":
    main()
