"""Capture the STD report screenshots (Phase C) from a live stack.

Drives headless Chromium against a running backend (``127.0.0.1:8000``) and
frontend dev server (``127.0.0.1:5173``) and stores 11 PNGs in
``docs/report_pack/04_std_testing/screenshots/``.

Usage::

    python scripts/capture_std_screenshots.py
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from playwright.sync_api import Page, expect, sync_playwright

BASE_URL = "http://127.0.0.1:5173"
SHOTS = Path("docs/report_pack/04_std_testing/screenshots")

CONSOLE_ERRORS: list[str] = []


def _shot(page: Page, name: str, *, full_page: bool = True) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / name), full_page=full_page)
    print(f"[shot] {name}")


def _login(page: Page, username: str, password: str) -> None:
    page.goto(BASE_URL)
    expect(page.locator(".login-card")).to_be_visible()
    page.get_by_label("Username").fill(username)
    page.get_by_label("Password").fill(password)
    page.click('button[type="submit"]')
    expect(page.locator("header h1")).to_be_visible()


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


def capture(page: Page) -> None:
    # 01 - empty login form with demo hints
    page.goto(BASE_URL)
    expect(page.locator(".login-card")).to_be_visible()
    page.get_by_label("Username").fill("")
    page.get_by_label("Password").fill("")
    _shot(page, "01_login_empty.png", full_page=False)

    # 02 - failed login shows a clear error
    page.get_by_label("Username").fill("admin")
    page.get_by_label("Password").fill("wrong-password")
    page.click('button[type="submit"]')
    expect(page.locator(".error")).to_be_visible()
    _shot(page, "02_login_error.png", full_page=False)

    # 03 - admin upload tab
    _login(page, "admin", "admin123")
    expect(page.locator(".role-badge")).to_have_text("ADMIN")
    _shot(page, "03_admin_upload_tab.png")

    # 04 - invalid upload -> friendly 400 error
    page.set_input_files(
        'input[type="file"]',
        files=[{"name": "invalid_schema.csv", "mimeType": "text/csv", "buffer": b"foo,bar\n1,2\n"}],
    )
    page.get_by_role("button", name="Upload", exact=True).click()
    expect(page.locator(".error")).to_be_visible(timeout=30_000)
    print("[info] upload error:", page.locator(".error").inner_text())
    _shot(page, "04_admin_upload_invalid_400.png")

    # 05/06/07 - real pipeline run on a foreign-schema dataset
    page.set_input_files(
        'input[type="file"]',
        files=[{"name": "foreign_std.csv", "mimeType": "text/csv", "buffer": _foreign_csv()}],
    )
    page.get_by_role("button", name="Upload", exact=True).click()
    expect(page.locator(".error")).to_have_count(0, timeout=30_000)
    page.get_by_role("button", name="Run pipeline").click()
    expect(page.get_by_role("heading", name="Algorithm comparison (silhouette)")).to_be_visible(
        timeout=180_000
    )
    expect(page.locator("table").first).to_be_visible(timeout=30_000)
    expect(page.locator("svg.recharts-surface").first).to_be_visible()
    _shot(page, "05_admin_results_overview.png")

    page.locator(".charts").scroll_into_view_if_needed()
    page.wait_for_timeout(800)  # let Recharts finish its entry animation
    page.locator(".charts").screenshot(path=str(SHOTS / "06_admin_results_charts.png"))
    print("[shot] 06_admin_results_charts.png")

    page.locator(".segments").first.scroll_into_view_if_needed()
    page.wait_for_timeout(400)
    _shot(page, "07_admin_marketing_cards.png")

    # 08 - admin ingestion tab (controls unlocked)
    page.get_by_role("button", name="Ingestion").click()
    expect(page.get_by_role("heading", name="Automated ingestion")).to_be_visible()
    expect(page.get_by_role("button", name="Enable")).to_be_enabled()
    _shot(page, "08_admin_ingestion_tab.png")
    page.get_by_role("button", name="Logout").click()

    # 09/10/11 - marketer read-only views
    _login(page, "marketer", "marketer123")
    expect(page.locator(".role-badge")).to_have_text("MARKETER")
    expect(page.get_by_role("button", name="Run pipeline")).to_be_disabled()
    expect(page.locator('input[type="file"]')).to_be_disabled()
    _shot(page, "09_marketer_upload_locked.png")

    page.get_by_role("button", name="Results").click()
    expect(page.locator("text=Run the pipeline first")).to_be_visible()
    _shot(page, "10_marketer_results_readonly.png")

    page.get_by_role("button", name="Ingestion").click()
    expect(page.get_by_role("button", name="Enable")).to_be_disabled()
    expect(page.get_by_role("button", name="Disable")).to_be_disabled()
    _shot(page, "11_marketer_ingestion_locked.png")


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on(
            "console",
            lambda msg: msg.type == "error" and CONSOLE_ERRORS.append(msg.text),
        )
        try:
            capture(page)
        finally:
            context.close()
            browser.close()
    real_errors = [e for e in CONSOLE_ERRORS if "favicon" not in e.lower()]
    print(f"[console] {len(real_errors)} error(s): {real_errors}")
    return 1 if real_errors else 0


if __name__ == "__main__":
    sys.exit(main())
