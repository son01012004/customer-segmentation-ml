"""Capture the v2.0 STD screenshots from a live local stack.

Drives headless Chromium against a running backend (``127.0.0.1:8000``) and
frontend dev server (``127.0.0.1:5173``) and stores 4 PNGs in
``docs/report_pack/04_std_testing/screenshots/``:

- ``12_v2_export_buttons.png``      export CSV/Excel on segment cards
- ``13_v2_compare_runs.png``        run comparison table + double bar chart
- ``14_v2_admin_audit_logs.png``    audit log tab as admin
- ``15_v2_marketer_audit_locked.png`` audit log tab as marketer (locked)

Usage::

    python scripts/capture_v2_screenshots.py
"""

from __future__ import annotations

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


def _transactions(n: int = 600, customers: int = 40, seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "InvoiceNo": [f"INV{i // 3:05d}" for i in range(n)],
            "StockCode": [f"SKU{rng.integers(0, 10):02d}" for _ in range(n)],
            "Description": "Áo dài lụa Hà Đông",
            "Quantity": rng.integers(1, 5, n),
            "InvoiceDate": pd.Timestamp("2026-01-01")
            + pd.to_timedelta(rng.integers(0, 200, n), unit="D"),
            "UnitPrice": rng.uniform(2.0, 40.0, n),
            "CustomerID": rng.integers(1, customers + 1, n),
            "Country": "Việt Nam",
        }
    )


def _upload(client_page: Page, name: str) -> None:
    client_page.locator('input[type="file"]').set_input_files(
        files=[
            {
                "name": name,
                "mimeType": "text/csv",
                "buffer": _transactions().to_csv(index=False).encode(),
            }
        ]
    )


def _run(client_page: Page) -> None:
    client_page.get_by_role("button", name="Run pipeline").click()
    # On success the dashboard switches to the Results tab, so wait for the
    # stable result heading instead of the transient job badge on Upload.
    expect(client_page.locator(".results-head")).to_be_visible(timeout=300_000)
    expect(client_page.locator(".segment-card").first).to_be_visible(timeout=60_000)


def capture(page: Page) -> None:
    _login(page, "admin", "admin123")
    _upload(page, "v2_capture.csv")
    page.get_by_role("button", name="Upload", exact=True).click()
    _run(page)

    # A second run on the same dataset so the comparison has two runs to pick.
    page.get_by_role("button", name="Upload & Run").click()
    _run(page)

    # 12 - export buttons on segment cards + global export
    expect(page.locator(".export-buttons").first).to_be_visible()
    _shot(page, "12_v2_export_buttons.png")

    # 13 - compare two runs on the same dataset
    expect(page.locator(".compare-runs")).to_be_visible(timeout=60_000)
    selects = page.locator(".compare-runs select")
    options = selects.first.locator("option").all_inner_texts()
    assert len(options) >= 3, options
    selects.nth(0).select_option(index=1)
    selects.nth(1).select_option(index=2)
    page.get_by_role("button", name="Compare").click()
    expect(page.locator(".compare-runs table").first).to_be_visible(timeout=60_000)
    expect(page.locator(".compare-runs .chart")).to_be_visible()
    _shot(page, "13_v2_compare_runs.png")

    # 14 - admin audit log tab
    page.get_by_role("button", name="Audit Log").click()
    expect(page.locator("table").first).to_be_visible(timeout=30_000)
    expect(page.locator("td .audit-action", has_text="UPLOAD_DATASET").first).to_be_visible(
        timeout=30_000
    )
    _shot(page, "14_v2_admin_audit_logs.png")

    # 15 - marketer sees the explicit lock state
    page.get_by_role("button", name="Logout").click()
    _login(page, "marketer", "marketer123")
    page.get_by_role("button", name="Audit Log").click()
    expect(page.get_by_test_id("audit-locked")).to_be_visible()
    _shot(page, "15_v2_marketer_audit_locked.png")


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1440, "height": 1000})
        page = context.new_page()
        page.on("console", lambda msg: msg.type == "error" and CONSOLE_ERRORS.append(msg.text))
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
