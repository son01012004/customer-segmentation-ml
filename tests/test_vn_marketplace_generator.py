"""Tests for the synthetic Vietnamese marketplace generator."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "generate_synthetic_vn_marketplace.py"


def _load_script():
    spec = importlib.util.spec_from_file_location("gen_vn", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def small_dataset():
    mod = _load_script()
    return mod.generate(n_orders=4000, n_customers=400, months=13, seed=7)


def test_required_columns(small_dataset: pd.DataFrame) -> None:
    assert {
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
    } <= set(small_dataset.columns)
    assert set(small_dataset["order_status"]) <= {"completed", "cancelled", "returned"}


def test_one_payment_method_per_order(small_dataset: pd.DataFrame) -> None:
    per_order = small_dataset.groupby("order_id")["payment_method"].nunique()
    assert (per_order == 1).all()


def test_cod_share_in_expected_band(small_dataset: pd.DataFrame) -> None:
    orders = small_dataset.drop_duplicates("order_id")
    cod_share = float((orders["payment_method"] == "cod").mean())
    assert 0.5 <= cod_share <= 0.75


def test_double_days_spike(small_dataset: pd.DataFrame) -> None:
    daily = small_dataset.groupby(small_dataset["order_date"].dt.date)["order_id"].nunique()
    double_days = [d for d in daily.index if d.strftime("%m-%d") in {"11-11", "12-12"}]
    assert double_days, "expected at least one 11.11 / 12.12 in the range"
    median_day = daily.median()
    assert daily[double_days].max() > 2 * median_day


def test_cod_returns_more_than_prepaid(small_dataset: pd.DataFrame) -> None:
    orders = small_dataset.drop_duplicates("order_id")
    cod = orders[orders["payment_method"] == "cod"]["order_status"]
    prepaid = orders[orders["payment_method"] != "cod"]["order_status"]
    assert (cod == "returned").mean() > (prepaid == "returned").mean()


def test_deterministic_for_fixed_seed() -> None:
    mod = _load_script()
    a = mod.generate(n_orders=500, n_customers=50, seed=11)
    b = mod.generate(n_orders=500, n_customers=50, seed=11)
    pd.testing.assert_frame_equal(a, b)
