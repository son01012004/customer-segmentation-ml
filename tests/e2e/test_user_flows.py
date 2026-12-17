"""Playwright end-to-end UI tests (Phase 3 QA).

These tests drive a real headless Chromium against a running stack:

- backend:  ``CS_BACKEND_HOME=<tmp> uvicorn backend.app.main:app --port 8000``
  (seeded with the 7 benchmark datasets);
- frontend: ``vite preview`` of the production build on port 4173
  (``VITE_API_TARGET`` points at the backend).

Run with::

    CS_E2E=1 pytest tests/e2e -q -m e2e

Screenshots are saved to ``docs/testing/screenshots/``. Without ``CS_E2E=1``
the module is skipped so the default suite never needs a browser.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from playwright.sync_api import Page, expect, sync_playwright

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(os.environ.get("CS_E2E") != "1", reason="set CS_E2E=1 to run browser E2E"),
]

BASE_URL = os.environ.get("CS_E2E_BASE_URL", "http://localhost:4173")
SHOTS = Path(os.environ.get("CS_E2E_SHOTS", "docs/testing/screenshots"))


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture()
def page(browser) -> Page:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    yield page
    context.close()


def _shot(page: Page, name: str) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / name), full_page=True)


def _login(page: Page, username: str, password: str) -> None:
    page.goto(BASE_URL)
    expect(page.locator(".login-card")).to_be_visible()
    page.fill(
        'input[value="admin"]' if username == "admin" else ".login-card input >> nth=0", username
    )
    page.fill('input[type="password"]', password)
    page.click('button[type="submit"]')
    expect(page.locator("header h1")).to_be_visible()


def test_login_page_renders(page: Page) -> None:
    page.goto(BASE_URL)
    expect(page.locator(".login-card h1")).to_have_text("Customer Segmentation")
    expect(page.locator(".demo-hint")).to_contain_text("admin / admin123")
    _shot(page, "01_login.png")


def test_admin_flow(page: Page) -> None:
    console_errors: list[str] = []
    page.on("console", lambda msg: msg.type == "error" and console_errors.append(msg.text))

    _login(page, "admin", "admin123")

    # role badge + session controls
    expect(page.locator(".role-badge")).to_have_text("ADMIN")
    expect(page.get_by_role("button", name="Logout")).to_be_visible()

    # 7 benchmark datasets were seeded (extra uploads may exist from prior runs)
    options = page.locator("select option")
    initial_count = options.count()
    assert initial_count >= 7, f"expected >= 7 seeded datasets, got {initial_count}"

    # results tab renders the Recharts charts and the metric table
    page.get_by_role("button", name="Results").click()
    expect(page.locator("text=Run the pipeline first")).to_be_visible()

    # ingestion tab
    page.get_by_role("button", name="Ingestion").click()
    expect(page.get_by_role("heading", name="Automated ingestion")).to_be_visible()
    expect(page.get_by_role("button", name="Enable")).to_be_enabled()
    _shot(page, "03_ingestion_admin.png")

    # upload a foreign-schema sample, run the job, wait for SUCCEEDED
    page.get_by_role("button", name="Upload & Run").click()
    page.set_input_files(
        'input[type="file"]',
        files=[
            {
                "name": "foreign_e2e.csv",
                "mimeType": "text/csv",
                "buffer": _foreign_csv(),
            }
        ],
    )
    page.get_by_role("button", name="Upload", exact=True).click()
    expect(options).to_have_count(initial_count + 1, timeout=30_000)

    page.get_by_role("button", name="Run pipeline").click()
    # On success the UI switches to the Results tab and the job badge is
    # unmounted, so wait for the rendered result instead of the badge.
    expect(page.get_by_role("heading", name="Algorithm comparison (silhouette)")).to_be_visible(
        timeout=180_000
    )

    # results for the new run: charts + table + segments + marketing
    expect(page.locator("table").first).to_be_visible(timeout=30_000)
    expect(page.locator("svg.recharts-surface").first).to_be_visible()
    expect(page.locator("h2", has_text="k = ")).to_be_visible()
    _shot(page, "02_results_admin.png")

    assert not [e for e in console_errors if "favicon" not in e.lower()], console_errors


def test_marketer_read_only_flow(page: Page) -> None:
    _login(page, "marketer", "marketer123")

    expect(page.locator(".role-badge")).to_have_text("MARKETER")
    # admin-only actions are disabled for the marketer
    expect(page.get_by_role("button", name="Run pipeline")).to_be_disabled()
    expect(page.locator('input[type="file"]')).to_be_disabled()
    expect(page.locator("text=Read-only role: upload is disabled.")).to_be_visible()
    _shot(page, "04_marketer_readonly.png")

    page.get_by_role("button", name="Ingestion").click()
    expect(page.get_by_role("button", name="Enable")).to_be_disabled()
    expect(page.get_by_role("button", name="Disable")).to_be_disabled()

    # results tab stays fully readable
    page.get_by_role("button", name="Results").click()
    expect(page.locator("text=Run the pipeline first")).to_be_visible()

    page.get_by_role("button", name="Logout").click()
    expect(page.locator(".login-card")).to_be_visible()


def _foreign_csv() -> bytes:
    rng = np.random.default_rng(5)
    n = 1200
    df = pd.DataFrame(
        {
            "order_id": [f"O{i // 3:05d}" for i in range(n)],
            "line_sku": [f"SKU{rng.integers(0, 12):02d}" for _ in range(n)],
            "product_title": "Item",
            "units": rng.integers(1, 4, n),
            "order_date": pd.Timestamp("2026-01-01")
            + pd.to_timedelta(rng.integers(0, 200, n), unit="D"),
            "amount": rng.uniform(2.0, 50.0, n),
            "buyer_id": rng.integers(1, 60, n),
            "ship_country": "VN",
        }
    )
    return df.to_csv(index=False).encode()
