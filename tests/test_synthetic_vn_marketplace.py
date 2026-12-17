"""Tests for the synthetic Vietnamese marketplace generator."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "generate_synthetic_vn_marketplace.py"
_REQUIRED = {
    "order_id",
    "customer_id",
    "order_date",
    "product_category",
    "quantity",
    "unit_price_vnd",
    "payment_method",
    "order_status",
    "voucher_used",
    "region",
}


def _load_script():
    spec = importlib.util.spec_from_file_location("vn_gen", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_generate_schema_and_columns() -> None:
    mod = _load_script()
    df = mod.generate(n_orders=2_000, n_customers=300, seed=1)
    assert set(df.columns) >= _REQUIRED
    assert df["order_id"].nunique() == 2_000  # one id per order, many lines
    assert set(df["order_status"]) <= {"completed", "cancelled", "returned"}
    assert set(df["payment_method"]) <= {"cod", "momo", "zalopay", "vnpay", "bank_transfer"}
    assert (df["quantity"] >= 1).all()
    assert (df["unit_price_vnd"] > 0).all()


def test_generate_is_deterministic() -> None:
    mod = _load_script()
    a = mod.generate(n_orders=500, n_customers=100, seed=7)
    b = mod.generate(n_orders=500, n_customers=100, seed=7)
    pd.testing.assert_frame_equal(a, b)


def test_double_day_spike_dominates() -> None:
    mod = _load_script()
    df = mod.generate(n_orders=40_000, n_customers=4_000, seed=3)
    per_day = df.drop_duplicates("order_id").groupby(df["order_date"].dt.strftime("%m-%d")).size()
    baseline = per_day.median()
    assert per_day["11-11"] > 2 * baseline
    assert per_day["12-12"] > 2 * baseline


def test_cod_returns_exceed_prepaid() -> None:
    mod = _load_script()
    df = mod.generate(n_orders=40_000, n_customers=4_000, seed=5)
    orders = df.drop_duplicates("order_id")
    cod = (orders[orders["payment_method"] == "cod"]["order_status"] == "returned").mean()
    prepaid = (orders[orders["payment_method"] != "cod"]["order_status"] == "returned").mean()
    assert cod > prepaid
    assert 0.3 < (orders["payment_method"] == "cod").mean() < 0.85


def test_one_payment_method_per_order() -> None:
    mod = _load_script()
    df = mod.generate(n_orders=1_000, n_customers=200, seed=2)
    assert df.groupby("order_id")["payment_method"].nunique().max() == 1
