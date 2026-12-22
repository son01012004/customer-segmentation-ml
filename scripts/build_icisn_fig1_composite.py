"""Rebuild Fig. 1 of the ICISN draft from ONE run pair of the demo UI.

Both panels come from the same two pipeline runs on the same uploaded demo
dataset (``icisn_demo_40.csv``):

- panel (a): the marketing brief line ``Allocated <x> of <y>`` plus the
  segment cards of the run, so the allocated total can be checked against the
  per-segment budgets;
- panel (b): only the Transition Matrix table (Run A seg / Run B seg /
  Retained / Retention %), never the metric-delta chart or the segment-share
  distribution.

Requires the FastAPI backend (127.0.0.1:8000) and the Vite frontend
(127.0.0.1:5173) to be running, plus Playwright Chromium.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

BASE = "http://127.0.0.1:5173"
OUT = Path(__file__).resolve().parents[1] / "icisn" / "figures"
WORK = Path("/tmp/icisn-fig1")


def demo_transactions(n: int = 600, customers: int = 40, seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "InvoiceNo": [f"INV{i // 3:05d}" for i in range(n)],
            "StockCode": [f"SKU{rng.integers(0, 10):02d}" for _ in range(n)],
            "Description": "Áo dài lụa Hà Đông",
            "Quantity": rng.integers(1, 5, n),
            "InvoiceDate": pd.Timestamp("2026-01-01")
            + pd.to_timedelta(rng.integers(0, 200, n), unit="D"),
            "UnitPrice": rng.uniform(2, 40, n),
            "CustomerID": rng.integers(1, customers + 1, n),
            "Country": "Việt Nam",
        }
    )


def capture() -> None:
    from playwright.sync_api import expect, sync_playwright

    WORK.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.goto(BASE)
        page.get_by_label("Username").fill("admin")
        page.get_by_label("Password").fill("admin123")
        page.click('button[type="submit"]')
        expect(page.locator("header h1")).to_be_visible()
        page.locator("input[type=file]").set_input_files(
            files=[
                {
                    "name": "icisn_demo_40.csv",
                    "mimeType": "text/csv",
                    "buffer": demo_transactions().to_csv(index=False).encode(),
                }
            ]
        )
        page.get_by_role("button", name="Upload", exact=True).click()
        expect(
            page.locator("select").first.locator("option", has_text="icisn_demo_40.csv").first
        ).to_be_attached(timeout=60000)
        # Two runs of the same dataset -> Transition Matrix is defined.
        for i in range(2):
            page.get_by_role("button", name="Run pipeline").click()
            expect(page.locator(".results-head")).to_be_visible(timeout=300000)
            expect(page.locator(".segment-card").first).to_be_visible(timeout=60000)
            if i == 0:
                page.get_by_role("button", name="Upload & Run").click()
        expect(page.locator(".compare-runs")).to_be_visible()
        selects = page.locator(".compare-runs select")
        options = selects.first.locator("option").all_inner_texts()
        selects.nth(0).select_option(index=len(options) - 2)
        selects.nth(1).select_option(index=len(options) - 1)
        page.get_by_role("button", name="Compare").click()
        expect(page.get_by_text("Transition Matrix (Run A → Run B)")).to_be_visible(timeout=60000)

        crops = {
            "panel_a_allocated": ".marketing p",
            "panel_a_segments": ".segments",
            "panel_b_transition": (
                '.compare-runs h4:has-text("Transition Matrix") + p + .table-wrap'
            ),
        }
        for name, selector in crops.items():
            loc = page.locator(selector).first
            print(name, loc.bounding_box())
            loc.screenshot(path=str(WORK / f"{name}.png"))
        browser.close()


def compose() -> Path:
    panel_w = 1100

    def scale(im: Image.Image) -> Image.Image:
        return im.resize((panel_w, round(im.height * panel_w / im.width)), Image.Resampling.LANCZOS)

    allocated = scale(Image.open(WORK / "panel_a_allocated.png").convert("RGB"))
    segments = scale(Image.open(WORK / "panel_a_segments.png").convert("RGB"))
    transition = scale(Image.open(WORK / "panel_b_transition.png").convert("RGB"))
    panel_a = Image.new("RGB", (panel_w, allocated.height + 4 + segments.height), "white")
    panel_a.paste(allocated, (0, 0))
    panel_a.paste(segments, (0, allocated.height + 4))

    title_h, label_h, pad = 46, 26, 20
    width = panel_w + pad * 2
    height = title_h + panel_a.height + label_h + transition.height + pad
    canvas = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(canvas)
    x = pad
    y_a = title_h
    y_b = y_a + panel_a.height + label_h
    canvas.paste(panel_a, (x, y_a))
    canvas.paste(transition, (x, y_b))
    draw.text(
        (x, 10), "(a) Segment cards and marketing brief (Allocated budget)", fill=(15, 23, 42)
    )
    draw.text(
        (x, y_a + panel_a.height + 4),
        "(b) Same-dataset run comparison: Transition Matrix",
        fill=(15, 23, 42),
    )

    out = OUT / "fig_ui_v2_composite.png"
    canvas.save(out, dpi=(300, 300), optimize=True)
    return out


def main() -> int:
    capture()
    out = compose()
    print(out, Image.open(out).size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
