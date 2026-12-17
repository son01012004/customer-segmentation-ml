"""Tests for the schema-mapping adapter."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from customer_segmentation.data.schema import RAW_TRANSACTION_COLUMNS
from customer_segmentation.data.schema_mapper import (
    DEFAULT_ALIASES,
    ColumnMappingError,
    SchemaMapper,
    load_mapping_config,
)


def _raw_online_retail(n: int = 20) -> pd.DataFrame:
    rng = range(n)
    return pd.DataFrame(
        {
            "InvoiceNo": [f"INV{i}" for i in rng],
            "StockCode": [f"SKU{i % 3}" for i in rng],
            "Description": [f"item {i % 3}" for i in rng],
            "Quantity": [i + 1 for i in rng],
            "InvoiceDate": pd.date_range("2011-01-01", periods=n, freq="h"),
            "UnitPrice": [1.5 + i for i in rng],
            "CustomerID": [1000 + (i % 4) for i in rng],
            "Country": ["UK"] * n,
        }
    )


def test_canonical_input_is_noop() -> None:
    df = _raw_online_retail()
    out, report = SchemaMapper().map_dataframe(df)
    assert list(out.columns) == list(RAW_TRANSACTION_COLUMNS)
    for col in RAW_TRANSACTION_COLUMNS:
        pd.testing.assert_series_equal(
            out[col].reset_index(drop=True), df[col].reset_index(drop=True), check_names=False
        )
    assert report.resolved["CustomerID"] == "CustomerID"


def test_input_not_mutated() -> None:
    df = _raw_online_retail()
    before = df.copy()
    SchemaMapper().map_dataframe(df)
    pd.testing.assert_frame_equal(df, before)


def test_alias_detection_renames_foreign_columns() -> None:
    df = pd.DataFrame(
        {
            "customer_id": [1, 2, 3, 1],
            "order_id": ["o1", "o2", "o3", "o4"],
            "order_date": pd.date_range("2022-01-01", periods=4),
            "qty": [2, 3, 1, 5],
            "price": [10.0, 5.0, 2.5, 1.0],
            "product_name": ["a", "b", "a", "c"],
        }
    )
    out, report = SchemaMapper().map_dataframe(df)
    assert list(out.columns) == list(RAW_TRANSACTION_COLUMNS)
    assert report.resolved["CustomerID"] == "customer_id"
    assert report.resolved["InvoiceNo"] == "order_id"
    assert report.resolved["InvoiceDate"] == "order_date"
    assert report.resolved["Quantity"] == "qty"
    assert report.resolved["UnitPrice"] == "price"
    assert report.resolved["Description"] == "product_name"
    # StockCode absent -> derived from Description.
    assert "StockCode" in report.derived


def test_explicit_mapping_overrides_aliases() -> None:
    df = pd.DataFrame(
        {
            "buyer": [1, 2],
            "order": ["a", "b"],
            "ts": pd.date_range("2021-01-01", periods=2),
            "units": [1, 2],
            "amount": [5.0, 6.0],
            "label": ["x", "y"],
            "sku": ["s1", "s2"],
        }
    )
    mapper = SchemaMapper(
        {
            "CustomerID": "buyer",
            "InvoiceNo": "order",
            "InvoiceDate": "ts",
            "Quantity": "units",
            "UnitPrice": "amount",
        }
    )
    out, report = SchemaMapper(mapper.mapping).map_dataframe(df)
    assert report.resolved["CustomerID"] == "buyer"
    assert out["CustomerID"].tolist() == [1, 2]


def test_unit_price_derived_from_revenue() -> None:
    df = pd.DataFrame(
        {
            "customer_id": [1, 1],
            "order_id": ["a", "b"],
            "timestamp": pd.date_range("2021-01-01", periods=2),
            "quantity": [2, 4],
            "revenue": [10.0, 20.0],
            "category": ["x", "y"],
        }
    )
    out, report = SchemaMapper().map_dataframe(df)
    assert report.derived["UnitPrice"].startswith("revenue")
    assert out["UnitPrice"].tolist() == [5.0, 5.0]


def test_missing_required_column_raises() -> None:
    df = pd.DataFrame({"foo": [1, 2], "bar": [3, 4]})
    with pytest.raises(ColumnMappingError, match="cannot map required"):
        SchemaMapper().map_dataframe(df)


def test_missing_required_column_non_strict_fills_na() -> None:
    df = pd.DataFrame({"foo": [1, 2], "bar": [3, 4]})
    out, _ = SchemaMapper().map_dataframe(df, strict=False)
    assert list(out.columns) == list(RAW_TRANSACTION_COLUMNS)
    assert out["Quantity"].isna().all()


def test_explicit_mapping_to_unknown_column_raises() -> None:
    df = pd.DataFrame({"a": [1]})
    with pytest.raises(ColumnMappingError, match="not in the dataset columns"):
        SchemaMapper({"CustomerID": "does_not_exist"}).map_dataframe(df, strict=False)


def test_non_dataframe_raises() -> None:
    with pytest.raises(ColumnMappingError):
        SchemaMapper().map_dataframe([1, 2, 3])  # type: ignore[arg-type]


def test_all_default_aliases_are_normalised_unique() -> None:
    for canonical, aliases in DEFAULT_ALIASES.items():
        assert aliases, f"{canonical} has no aliases"
        lowered = [a.lower() for a in aliases]
        assert len(lowered) == len(set(lowered))


def test_load_mapping_config_yaml(tmp_path: Path) -> None:
    cfg = tmp_path / "m.yaml"
    cfg.write_text(
        "column_mapping:\n"
        "  customer_id: buyer_id\n"
        "  transaction_id: order_no\n"
        "  quantity: qty\n",
        encoding="utf-8",
    )
    mapper = load_mapping_config(cfg)
    assert mapper.mapping["CustomerID"] == "buyer_id"
    assert mapper.mapping["InvoiceNo"] == "order_no"
    assert mapper.mapping["Quantity"] == "qty"


def test_load_mapping_config_flat(tmp_path: Path) -> None:
    cfg = tmp_path / "m.yaml"
    cfg.write_text("CustomerID: cid\nQuantity: n\n", encoding="utf-8")
    mapper = load_mapping_config(cfg)
    assert mapper.mapping == {"CustomerID": "cid", "Quantity": "n"}


def test_mapping_report_roundtrip() -> None:
    df = _raw_online_retail()
    _, report = SchemaMapper().map_dataframe(df)
    d = report.to_dict()
    assert "resolved" in d and "derived" in d
    assert d["resolved"]["InvoiceNo"] == "InvoiceNo"
