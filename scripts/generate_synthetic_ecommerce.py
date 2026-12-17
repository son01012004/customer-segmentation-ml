#!/usr/bin/env python3
"""Generate a realistic synthetic e-commerce transaction dataset.

Used as an independent third dataset for cross-dataset benchmarking when no
external download is available. The output is deliberately *not* in the UCI
schema: it uses snake_case e-commerce column names so the run also exercises
the :class:`SchemaMapper` adapter.

Behavioural model (per customer):
- latent segment (champions / loyal / at-risk / hibernating / new) drawn
  from a Dirichlet-like weight vector;
- purchase intensity, basket size and price sensitivity depend on segment;
- seasonal multiplier over the calendar year (peaks in Nov-Dec);
- Poisson arrival process for purchase times, log-normal basket values,
  and ~3% anomalous rows (negative quantities, missing customer ids,
  duplicated lines) to mimic real data noise.

Usage::

    python scripts/generate_synthetic_ecommerce.py \
        --output data/raw/external/synthetic_ecommerce.csv \
        --customers 15000 --transactions 300000 --seed 42
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

_SEGMENTS = {
    "champions": {"weight": 0.08, "purchases": 18.0, "basket": 220.0, "items": 4.0},
    "loyal": {"weight": 0.17, "purchases": 10.0, "basket": 140.0, "items": 3.0},
    "promising": {"weight": 0.15, "purchases": 5.0, "basket": 90.0, "items": 2.5},
    "at_risk": {"weight": 0.20, "purchases": 6.0, "basket": 110.0, "items": 2.0},
    "hibernating": {"weight": 0.30, "purchases": 2.0, "basket": 55.0, "items": 1.5},
    "new": {"weight": 0.10, "purchases": 1.5, "basket": 70.0, "items": 2.0},
}

_CATEGORIES = [
    "home_decor",
    "electronics",
    "fashion",
    "beauty",
    "sports",
    "books",
    "toys",
    "garden",
]

_MONTH_SEASONALITY = np.array(
    [0.85, 0.80, 0.90, 0.95, 1.00, 0.95, 0.90, 0.95, 1.05, 1.10, 1.35, 1.45]
)


def _seasonal_weight(timestamps: pd.Series) -> np.ndarray:
    months = timestamps.dt.month.to_numpy() - 1
    return _MONTH_SEASONALITY[months]


def generate(
    *,
    n_customers: int,
    n_transactions: int,
    seed: int,
    start: str = "2022-01-01",
    end: str = "2023-12-31",
) -> pd.DataFrame:
    """Generate a synthetic transaction table with foreign column names."""
    rng = np.random.default_rng(seed)
    names = list(_SEGMENTS)
    weights = np.array([_SEGMENTS[n]["weight"] for n in names], dtype=float)
    weights /= weights.sum()
    segment_of_customer = rng.choice(names, size=n_customers, p=weights)

    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end)
    span_days = (end_ts - start_ts).days

    # Each customer's activity window: some join late, some churn early.
    first_offset = rng.integers(0, max(span_days - 30, 1), size=n_customers)
    tenure = np.array(
        [rng.integers(30, span_days - first_offset[i] + 1) for i in range(n_customers)]
    )

    # Purchase count per customer, scaled so the total ≈ n_transactions.
    base = np.array([_SEGMENTS[s]["purchases"] for s in segment_of_customer])
    base *= rng.lognormal(mean=0.0, sigma=0.35, size=n_customers)
    scale = n_transactions / base.sum()
    purchase_counts = np.maximum(1, np.round(base * scale).astype(int))

    rows = []
    order_seq = 0
    for cid in range(n_customers):
        seg = segment_of_customer[cid]
        params = _SEGMENTS[seg]
        n_purch = purchase_counts[cid]
        # Uniform-ish purchase days inside the customer's window.
        day_offsets = rng.integers(0, max(tenure[cid], 1), size=n_purch) + first_offset[cid]
        day_offsets = np.clip(day_offsets, 0, span_days)
        purchase_days = start_ts + pd.to_timedelta(day_offsets, unit="D")
        purchase_days = pd.DatetimeIndex(purchase_days).sort_values()

        for ts_day in purchase_days:
            order_seq += 1
            hour = int(rng.integers(7, 23))
            ts = ts_day + pd.Timedelta(hours=hour, minutes=int(rng.integers(0, 60)))
            n_items = max(1, int(rng.poisson(params["items"])))
            for _ in range(n_items):
                category = _CATEGORIES[int(rng.integers(0, len(_CATEGORIES)))]
                unit_price = float(
                    np.round(rng.lognormal(mean=np.log(params["basket"] / n_items), sigma=0.5), 2)
                )
                qty = int(max(1, rng.poisson(2) + 1))
                rows.append(
                    {
                        "order_id": f"ORD{order_seq:07d}",
                        "product_id": f"P{category[:3].upper()}{int(rng.integers(1, 500)):04d}",
                        "category": category,
                        "qty": qty,
                        "order_date": ts,
                        "price": unit_price,
                        "customer_id": f"C{cid:06d}",
                        "ship_country": str(
                            rng.choice(
                                ["VN", "US", "UK", "DE", "FR", "JP"],
                                p=[0.5, 0.2, 0.1, 0.08, 0.07, 0.05],
                            )
                        ),
                    }
                )

    df = pd.DataFrame(rows)

    # ---- inject noise ----------------------------------------------------
    n = len(df)
    # 2% negative quantities (returns / corrections)
    neg_idx = rng.choice(n, size=max(1, int(0.02 * n)), replace=False)
    df.loc[neg_idx, "qty"] = -df.loc[neg_idx, "qty"].abs()
    # 1% missing customer ids
    miss_idx = rng.choice(n, size=max(1, int(0.01 * n)), replace=False)
    df.loc[miss_idx, "customer_id"] = None
    # 1% duplicate lines
    dup_idx = rng.choice(n, size=max(1, int(0.01 * n)), replace=False)
    df = pd.concat([df, df.iloc[dup_idx]], ignore_index=True)
    # 0.5% zero prices
    zero_idx = rng.choice(len(df), size=max(1, int(0.005 * len(df))), replace=False)
    df.loc[zero_idx, "price"] = 0.0

    # Seasonal thinning: drop a fraction of rows in the low season.
    keep_prob = _seasonal_weight(df["order_date"]) / _MONTH_SEASONALITY.max()
    keep = rng.random(len(df)) < np.clip(keep_prob, 0.55, 1.0)
    df = df.loc[keep].reset_index(drop=True)

    df = df.sample(frac=1.0, random_state=seed).reset_index(drop=True)
    return df


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/raw/external/synthetic_ecommerce.csv"),
        help="Output CSV path.",
    )
    parser.add_argument("--customers", type=int, default=15000)
    parser.add_argument("--transactions", type=int, default=300000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--start", default="2022-01-01")
    parser.add_argument("--end", default="2023-12-31")
    args = parser.parse_args(argv)

    df = generate(
        n_customers=args.customers,
        n_transactions=args.transactions,
        seed=args.seed,
        start=args.start,
        end=args.end,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)
    n_customers = df["customer_id"].nunique(dropna=True)
    print(f"wrote {len(df):,} rows / {n_customers:,} customers -> {args.output}")
    print(f"columns: {list(df.columns)}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
