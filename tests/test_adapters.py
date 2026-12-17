"""Tests for the multi-source dataset adapters."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from customer_segmentation.data.adapters import (
    load_amazon,
    load_olist,
    load_rees46,
    load_vn_marketplace,
)
from customer_segmentation.data.schema import RAW_TRANSACTION_COLUMNS


def _write_olist_fixture(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {
            "order_id": ["o1", "o2", "o3"],
            "customer_id": ["c1", "c2", "c3"],
            "order_status": ["delivered", "delivered", "canceled"],
            "order_purchase_timestamp": [
                "2018-01-01 10:00:00",
                "2018-01-02 11:00:00",
                "2018-01-03 12:00:00",
            ],
        }
    ).to_csv(folder / "olist_orders_dataset.csv", index=False)
    pd.DataFrame(
        {
            "order_id": ["o1", "o1", "o2", "o3"],
            "order_item_id": [1, 2, 1, 1],
            "product_id": ["p1", "p2", "p1", "p2"],
            "seller_id": ["s1"] * 4,
            "shipping_limit_date": ["2018-01-05"] * 4,
            "price": [10.0, 20.0, 30.0, 40.0],
            "freight_value": [1.0, 2.0, 3.0, 4.0],
        }
    ).to_csv(folder / "olist_order_items_dataset.csv", index=False)
    # c1 and c2 belong to the SAME real customer (same customer_unique_id).
    pd.DataFrame(
        {
            "customer_id": ["c1", "c2", "c3"],
            "customer_unique_id": ["u1", "u1", "u3"],
            "customer_zip_code_prefix": [1, 1, 2],
            "customer_city": ["a", "a", "b"],
            "customer_state": ["SP", "SP", "RJ"],
        }
    ).to_csv(folder / "olist_customers_dataset.csv", index=False)
    pd.DataFrame(
        {
            "order_id": ["o1", "o2", "o3"],
            "payment_sequential": [1, 1, 1],
            "payment_type": ["credit_card"] * 3,
            "payment_installments": [1, 2, 1],
            "payment_value": [30.0, 30.0, 40.0],
        }
    ).to_csv(folder / "olist_order_payments_dataset.csv", index=False)
    pd.DataFrame(
        {
            "review_id": ["r1", "r2"],
            "order_id": ["o1", "o2"],
            "review_score": [5, 3],
            "review_comment_title": [None, None],
            "review_comment_message": [None, None],
            "review_creation_date": ["2018-01-06", "2018-01-07"],
            "review_answer_timestamp": ["2018-01-07", "2018-01-08"],
        }
    ).to_csv(folder / "olist_order_reviews_dataset.csv", index=False)
    pd.DataFrame(
        {
            "product_id": ["p1", "p2"],
            "product_category_name": ["beleza_saude", "moveis"],
        }
    ).to_csv(folder / "olist_products_dataset.csv", index=False)
    pd.DataFrame(
        {
            "product_category_name": ["beleza_saude", "moveis"],
            "product_category_name_english": ["health_beauty", "furniture"],
        }
    ).to_csv(folder / "product_category_name_translation.csv", index=False)


def test_olist_groups_by_customer_unique_id(tmp_path: Path) -> None:
    _write_olist_fixture(tmp_path)
    res = load_olist(tmp_path)
    tx = res.transactions
    assert list(tx.columns) == list(RAW_TRANSACTION_COLUMNS)
    # c1 and c2 -> same real customer u1 (only o1, o2 are kept: o3 is canceled).
    assert tx["CustomerID"].nunique() == 1
    assert res.inventory["unique_customer_unique_id"] == 2
    # The canceled order o3 is excluded from purchasable transactions.
    assert "o3" not in set(tx["InvoiceNo"])
    assert "olist_cancelled_ratio" in res.extras.columns


def test_amazon_direct_mapping(tmp_path: Path) -> None:
    path = tmp_path / "Amazon.csv"
    pd.DataFrame(
        {
            "OrderID": ["a1", "a2"],
            "OrderDate": ["2023-01-01", "2023-02-01"],
            "CustomerID": ["c1", "c1"],
            "CustomerName": ["x", "x"],
            "ProductID": ["p1", "p2"],
            "ProductName": ["i1", "i2"],
            "Category": ["Books", "Toys"],
            "Brand": ["b", "b"],
            "Quantity": [2, 1],
            "UnitPrice": [10.0, 20.0],
            "Discount": [0.0, 0.1],
            "Tax": [1.0, 2.0],
            "ShippingCost": [0.5, 0.7],
            "TotalAmount": [21.0, 22.0],
            "PaymentMethod": ["UPI", "Cash on Delivery"],
            "OrderStatus": ["Delivered", "Cancelled"],
            "City": ["a", "b"],
            "State": ["TX", "CA"],
            "Country": ["India", "United States"],
            "SellerID": ["s1", "s2"],
        }
    ).to_csv(path, index=False)
    res = load_amazon(path)
    assert list(res.transactions.columns) == list(RAW_TRANSACTION_COLUMNS)
    assert res.transactions["CustomerID"].tolist() == ["c1", "c1"]
    assert res.transactions["Quantity"].tolist() == [2, 1]
    assert res.inventory["rows"] == 2
    assert "amazon_cancelled_ratio" in res.extras.columns
    assert res.extras.loc["c1", "amazon_cancelled_ratio"] == 0.5


def test_rees46_samples_views_but_keeps_purchases(tmp_path: Path) -> None:
    path = tmp_path / "2019-Nov.csv"
    rows = []
    for i in range(2000):
        rows.append(
            {
                "event_time": f"2019-11-01 00:00:{i % 60:02d} UTC",
                "event_type": "view",
                "product_id": 1000 + i,
                "category_id": 1,
                "category_code": "electronics.smartphone",
                "brand": "b",
                "price": 10.0,
                "user_id": 1 + i % 50,
                "user_session": "s",
            }
        )
    for i in range(20):
        rows.append(
            {
                "event_time": f"2019-11-02 00:00:{i:02d} UTC",
                "event_type": "purchase",
                "product_id": 5000 + i,
                "category_id": 2,
                "category_code": "appliances.washer",
                "brand": "b",
                "price": 100.0,
                "user_id": 1 + i,
                "user_session": "s",
            }
        )
    pd.DataFrame(rows).to_csv(path, index=False)
    res = load_rees46(path, chunk_size=500)
    assert (res.transactions["InvoiceNo"].str.startswith("")).all()
    # All 20 purchases survive; views are sampled.
    assert len(res.transactions) == 20
    assert res.inventory["total_events"] == 2020
    assert res.inventory["event_counts"]["purchase"] == 20
    assert {"rees46_conversion_rate", "rees46_cart_abandonment_rate"} <= set(res.extras.columns)
    assert list(res.transactions.columns) == list(RAW_TRANSACTION_COLUMNS)


def test_vn_marketplace_features(tmp_path: Path) -> None:
    path = tmp_path / "vn.parquet"
    pd.DataFrame(
        {
            "order_id": ["o1", "o1", "o2", "o3"],
            "customer_id": ["c1", "c1", "c1", "c2"],
            "order_date": pd.to_datetime(["2024-11-11", "2024-11-11", "2024-12-12", "2024-01-05"]),
            "product_category": ["fashion"] * 4,
            "quantity": [1, 2, 1, 1],
            "unit_price_vnd": [100_000.0, 50_000.0, 200_000.0, 300_000.0],
            "payment_method": ["cod", "cod", "momo", "cod"],
            "order_status": ["completed", "completed", "returned", "completed"],
            "voucher_used": [True, False, False, False],
            "region": ["Ha Noi", "Ha Noi", "Ha Noi", "Da Nang"],
        }
    ).to_parquet(path, index=False)
    res = load_vn_marketplace(path)
    assert list(res.transactions.columns) == list(RAW_TRANSACTION_COLUMNS)
    assert res.inventory["orders"] == 3
    assert res.inventory["customers"] == 2
    ex = res.extras
    assert {"vn_cod_ratio", "vn_return_rate", "vn_double_day_ratio"} <= set(ex.columns)
    # c1: 3 lines, 2 COD, 1 returned, all 3 lines on a double day.
    assert ex.loc["c1", "vn_cod_ratio"] == 2 / 3
    assert ex.loc["c1", "vn_return_rate"] == 1 / 3
    assert ex.loc["c1", "vn_double_day_ratio"] == 1.0
    # c2: single line, not a double day.
    assert ex.loc["c2", "vn_double_day_ratio"] == 0.0
