#!/usr/bin/env python3
"""Generate a realistic synthetic Vietnamese marketplace transaction dataset.

The generator models the behaviour of a Vietnamese multi-category e-commerce
platform:

- **Seasonality** -- a weekly cycle (weekend uplift), Tet/holiday peaks and
  *mega-sale double days* (01.01, 09.09, 10.10, 11.11, 12.12) plus a
  pay-day spike at the beginning and end of each month.
- **Customer behaviours** -- a Dirichlet mixture of latent segments (heavy
  bargain hunters, loyal repeat buyers, one-off newcomers, at-risk/dormant
  customers) that determines order frequency, basket size and price
  sensitivity.
- **Payments** -- COD (~55-65% overall) vs prepaid wallets (MoMo, ZaloPay,
  VNPay) and bank transfer, with COD share rising for cheap orders.
- **Returns / cancellations** -- much higher for COD (8-15%) than for
  prepaid orders (2-4%).
- **Categories** -- fashion, electronics, mobile, home, beauty, groceries,
  mother & baby, sports, books, accessories, with Vietnamese price bands.

Output (default)::

    data/raw/synthetic_vn/vn_marketplace_orders.parquet   # full dataset
    data/raw/synthetic_vn/vn_marketplace_orders_sample.csv # 5,000-row sample

The script is deterministic for a fixed ``--seed``.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = _REPO_ROOT / "data" / "raw" / "synthetic_vn" / "vn_marketplace_orders.parquet"
DEFAULT_SAMPLE = _REPO_ROOT / "data" / "raw" / "synthetic_vn" / "vn_marketplace_orders_sample.csv"

# -- behaviour segments -----------------------------------------------------
# name -> (share, orders/year, basket size, avg price multiplier, cod_pref)
SEGMENTS: dict[str, tuple[float, float, float, float, float]] = {
    "bargain_hunter": (0.30, 14.0, 1.4, 0.55, 0.72),
    "loyal_repeat": (0.20, 18.0, 1.7, 0.90, 0.50),
    "electronics_splurger": (0.10, 8.0, 1.2, 1.90, 0.45),
    "family_grocer": (0.15, 20.0, 2.3, 0.45, 0.62),
    "newcomer": (0.15, 2.5, 1.2, 0.80, 0.55),
    "at_risk_dormant": (0.10, 4.0, 1.3, 0.70, 0.52),
}

# -- product categories -----------------------------------------------------
# name -> (weight, price median VND, price sigma (log space), quantity median)
CATEGORIES: dict[str, tuple[float, float, float, float]] = {
    "fashion": (0.24, 260_000, 0.75, 1),
    "home_living": (0.13, 380_000, 0.85, 1),
    "beauty": (0.12, 230_000, 0.70, 1),
    "mobile_accessories": (0.11, 190_000, 0.65, 2),
    "electronics": (0.10, 4_200_000, 1.05, 1),
    "mother_baby": (0.08, 320_000, 0.75, 2),
    "groceries": (0.07, 120_000, 0.55, 3),
    "sports_outdoor": (0.06, 450_000, 0.80, 1),
    "books_stationery": (0.05, 110_000, 0.45, 2),
    "phone_tablet": (0.04, 6_800_000, 0.85, 1),
}

REGIONS: dict[str, tuple[float, str]] = {
    "Ho Chi Minh City": (0.36, "South"),
    "Ha Noi": (0.25, "North"),
    "Da Nang": (0.08, "Central"),
    "Binh Duong": (0.06, "South"),
    "Dong Nai": (0.05, "South"),
    "Hai Phong": (0.05, "North"),
    "Can Tho": (0.04, "South"),
    "Khanh Hoa": (0.03, "Central"),
    "Nghe An": (0.03, "North"),
    "Lam Dong": (0.02, "Central"),
    "Others": (0.03, "Other"),
}

PREPAID_METHODS: dict[str, float] = {
    "momo": 0.45,
    "zalopay": 0.20,
    "vnpay": 0.20,
    "bank_transfer": 0.15,
}

# Mega-sale double days (month.day) -> multiplier.
DOUBLE_DAYS: dict[tuple[int, int], float] = {
    (1, 1): 2.2,
    (9, 9): 2.4,
    (10, 10): 2.5,
    (11, 11): 4.2,
    (12, 12): 4.0,
}


def _daily_intensity(dates: pd.DatetimeIndex, rng: np.random.Generator) -> np.ndarray:
    """Relative order volume for each calendar day (seasonality + sale spikes)."""
    weekday = dates.dayofweek.to_numpy()
    intensity = np.where(weekday >= 5, 1.25, 1.0).astype(float)  # weekends

    day = dates.day.to_numpy()
    # Pay-day: first 3 and last 3 days of the month.
    intensity *= np.where((day <= 3) | (day >= 29), 1.35, 1.0)

    # Tan Suu (Jan-Feb) slowdown, Tet holiday dip.
    month = dates.month.to_numpy()
    intensity *= np.where(month == 2, 0.7, 1.0)

    # Double days.
    for (m, d), mult in DOUBLE_DAYS.items():
        intensity *= np.where((month == m) & (day == d), mult, 1.0)
    # X-mas shopping ramp.
    intensity *= np.where((month == 12) & (day >= 15) & (day <= 23), 1.4, 1.0)
    # A little random day-to-day noise so the series is not perfectly smooth.
    intensity *= rng.uniform(0.9, 1.1, len(dates))
    return intensity / intensity.sum()


def _choose_customers(n_customers: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Return (segment name per customer, cod preference per customer)."""
    names = list(SEGMENTS)
    probs = np.array([SEGMENTS[n][0] for n in names])
    probs /= probs.sum()
    segments = rng.choice(names, size=n_customers, p=probs)
    cod_pref = np.array([SEGMENTS[s][4] for s in segments]) * rng.uniform(0.85, 1.15, n_customers)
    return segments, np.clip(cod_pref, 0.05, 0.98)


def generate(
    n_orders: int = 500_000,
    n_customers: int = 28_000,
    *,
    start: str = "2024-01-01",
    months: int = 15,
    seed: int = 2024,
) -> pd.DataFrame:
    """Generate ``n_orders`` orders from ``n_customers`` customers.

    Returns a per-order DataFrame with line-level quantities expanded into
    one row per order (each row is an order line).
    """
    rng = np.random.default_rng(seed)
    start_ts = pd.Timestamp(start)
    end_ts = start_ts + pd.DateOffset(months=months)
    dates = pd.date_range(start_ts.normalize(), end_ts, freq="D")
    weights = _daily_intensity(dates, rng)

    segments, cod_pref = _choose_customers(n_customers, rng)

    # -- order timestamps: pick days by seasonality, time of day by habit ----
    order_days = rng.choice(dates, size=n_orders, p=weights)
    hour_probs = np.array(
        [
            0.5,
            0.3,
            0.2,
            0.2,
            0.3,
            0.6,
            1.2,
            2.0,
            3.0,
            3.6,
            3.8,
            3.6,
            3.4,
            3.2,
            3.0,
            2.9,
            3.0,
            3.2,
            3.6,
            4.2,
            4.6,
            4.2,
            3.0,
            1.4,
        ]
    )
    hour_probs /= hour_probs.sum()
    hours = rng.choice(np.arange(24), size=n_orders, p=hour_probs)
    minutes = rng.integers(0, 60, n_orders)
    order_date = (
        pd.to_datetime(order_days)
        + pd.to_timedelta(hours, unit="h")
        + pd.to_timedelta(minutes, unit="m")
    )

    # -- customer per order (heavier customers place more orders) -----------
    order_weight = np.array([SEGMENTS[s][1] for s in segments])
    order_weight = order_weight / order_weight.sum()
    customer_idx = rng.choice(n_customers, size=n_orders, p=order_weight)
    seg = segments[customer_idx]
    cod_p = cod_pref[customer_idx]

    # -- category & lines ----------------------------------------------------
    cat_names = list(CATEGORIES)
    cat_probs = np.array([CATEGORIES[c][0] for c in cat_names])
    cat_probs /= cat_probs.sum()
    categories = rng.choice(cat_names, size=n_orders, p=cat_probs)

    basket_n = np.array([SEGMENTS[s][2] for s in seg])
    n_lines = np.clip(rng.poisson(basket_n) + 1, 1, 8)

    # Double-day orders have slightly larger baskets.
    is_double = np.zeros(n_orders, dtype=bool)
    for m, d in DOUBLE_DAYS:
        is_double |= (order_date.month.to_numpy() == m) & (order_date.day.to_numpy() == d)
    n_lines = np.clip(n_lines + is_double.astype(int), 1, 10)

    rows = []
    order_ids = [f"VN{i:09d}" for i in range(n_orders)]
    line_counter = 0
    for i in range(n_orders):
        category = categories[i]
        _, med_price, sigma, qty_med = CATEGORIES[category]
        price_mult = SEGMENTS[seg[i]][3]
        for _line in range(n_lines[i]):
            unit_price = float(rng.lognormal(np.log(med_price * price_mult), sigma))
            unit_price = float(np.clip(unit_price, 19_000, 120_000_000))
            quantity = int(max(1, rng.poisson(qty_med)))
            line_counter += 1
            rows.append(
                (
                    order_ids[i],
                    f"C{customer_idx[i]:07d}",
                    order_date[i],
                    category,
                    quantity,
                    round(unit_price, 0),
                    float(cod_p[i]),
                    is_double[i],
                    seg[i],
                )
            )

    df = pd.DataFrame(
        rows,
        columns=[
            "order_id",
            "customer_id",
            "order_date",
            "product_category",
            "quantity",
            "unit_price_vnd",
            "cod_prob",
            "is_double_day",
            "segment",
        ],
    )

    # -- payment method (decided per ORDER: one method per order) ------------
    first_line = df.groupby("order_id", sort=False).head(1)
    order_ids = first_line["order_id"].to_numpy()
    is_cod_order = rng.random(len(order_ids)) < first_line["cod_prob"].to_numpy()
    method_names = list(PREPAID_METHODS)
    method_probs = np.array(list(PREPAID_METHODS.values()))
    method_probs /= method_probs.sum()
    order_method = np.where(
        is_cod_order, "cod", rng.choice(method_names, size=len(order_ids), p=method_probs)
    )
    df["payment_method"] = df["order_id"].map(dict(zip(order_ids, order_method, strict=True)))
    df = df.drop(columns=["cod_prob", "is_double_day", "segment"])

    # -- order status: COD returns/cancels far more often ---------------------
    # The outcome is decided per ORDER (not per line) so line rows stay
    # consistent and the realised rate matches the intended probability.
    order_value = (df["quantity"] * df["unit_price_vnd"]).groupby(df["order_id"]).sum()
    high_value = order_value > order_value.quantile(0.8)

    is_cod_order = order_method == "cod"
    big = high_value.reindex(order_ids).to_numpy()

    p_return = np.where(is_cod_order, np.where(big, 0.15, 0.09), np.where(big, 0.04, 0.02))
    p_cancel = np.where(is_cod_order, 0.05, 0.015)
    r_return, r_cancel = rng.random(len(order_ids)), rng.random(len(order_ids))

    outcome = np.full(len(order_ids), "completed", dtype=object)
    cancelled = r_cancel < p_cancel
    returned = (~cancelled) & (r_return < p_return)
    outcome[cancelled] = "cancelled"
    outcome[returned] = "returned"
    df["order_status"] = df["order_id"].map(dict(zip(order_ids, outcome, strict=True)))

    # -- voucher, region -------------------------------------------------------
    voucher_p = (
        df["product_category"]
        .map(lambda c: 0.28 if c in {"fashion", "groceries", "beauty"} else 0.18)
        .to_numpy()
    )
    df["voucher_used"] = rng.random(len(df)) < voucher_p

    region_names = list(REGIONS)
    region_probs = np.array([REGIONS[r][0] for r in region_names])
    region_probs /= region_probs.sum()
    customer_region = rng.choice(region_names, size=n_customers, p=region_probs)
    df["region"] = df["customer_id"].map(
        dict(zip([f"C{i:07d}" for i in range(n_customers)], customer_region, strict=True))
    )

    return df.sort_values("order_date").reset_index(drop=True)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Generate a synthetic Vietnamese marketplace dataset.")
    p.add_argument("--orders", type=int, default=500_000, help="number of order lines")
    p.add_argument("--customers", type=int, default=28_000)
    p.add_argument("--start", default="2024-01-01")
    p.add_argument("--months", type=int, default=15)
    p.add_argument("--seed", type=int, default=2024)
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.add_argument("--sample", type=Path, default=DEFAULT_SAMPLE)
    p.add_argument("--sample-rows", type=int, default=5_000)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    df = generate(
        n_orders=args.orders,
        n_customers=args.customers,
        start=args.start,
        months=args.months,
        seed=args.seed,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(args.output, index=False)
    sample = df.sample(min(args.sample_rows, len(df)), random_state=args.seed)
    args.sample.parent.mkdir(parents=True, exist_ok=True)
    sample.to_csv(args.sample, index=False)

    print(f"rows         : {len(df):,}")
    print(f"customers    : {df['customer_id'].nunique():,}")
    print(f"orders       : {df['order_id'].nunique():,}")
    print(f"date range   : {df['order_date'].min().date()} -> {df['order_date'].max().date()}")
    cod = (df["payment_method"] == "cod").mean()
    print(f"COD share    : {cod:.1%}")
    print(f"return rate  : {(df['order_status'] == 'returned').mean():.1%}")
    print(f"cancel rate  : {(df['order_status'] == 'cancelled').mean():.1%}")
    print(f"parquet      : {args.output}")
    print(f"sample csv   : {args.sample} ({len(sample):,} rows)")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
