"""Dataset adapters for the multi-source benchmark.

Each adapter turns one raw e-commerce dataset into:

- a **canonical transaction frame** (``RAW_TRANSACTION_COLUMNS``) that the
  shared feature pipeline understands, and
- an optional **customer-level extras frame** indexed by ``CustomerID`` with
  dataset-specific behavioural features (conversion, COD ratio, ...).

Adapters never mutate the raw files and return a plain JSON-serialisable
inventory dict describing what was read and how it was mapped.

Sources
-------
- ``olist``          Brazilian marketplace (orders/items/customers/payments/reviews)
- ``rees46``         clickstream events (view / cart / purchase), chunked + sampled
- ``amazon``         order lines with a flat retail schema
- ``vn_marketplace`` synthetic Vietnamese marketplace (parquet)

The UCI Online Retail datasets are handled by the caller (Excel) and mapped
through :class:`SchemaMapper` directly, so they have no adapter here.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from customer_segmentation.data.schema import RAW_TRANSACTION_COLUMNS

__all__ = [
    "AdapterResult",
    "load_amazon",
    "load_olist",
    "load_rees46",
    "load_vn_marketplace",
]

# Raw category codes -> English labels (avoids hardcoding a long dict).
_CATEGORY_TRANSLATION_FILE = "product_category_name_translation.csv"


class AdapterResult:
    """Canonical frame + customer extras + inventory report."""

    def __init__(
        self,
        name: str,
        transactions: pd.DataFrame,
        extras: pd.DataFrame | None = None,
        inventory: dict[str, Any] | None = None,
    ) -> None:
        self.name = name
        self.transactions = transactions
        self.extras = extras
        self.inventory = inventory or {}

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"AdapterResult({self.name!r}, rows={len(self.transactions):,}, extras={self.extras is not None})"


def _canonical(df: pd.DataFrame, **columns: Any) -> pd.DataFrame:
    """Select ``columns`` (canonical -> source) into the canonical layout."""
    out = pd.DataFrame(index=df.index)
    for canonical, source in columns.items():
        out[canonical] = df[source]
    if "Country" not in columns:
        out["Country"] = "UNKNOWN"
    return out[list(RAW_TRANSACTION_COLUMNS)]


# ---------------------------------------------------------------------------
# Olist
# ---------------------------------------------------------------------------
def load_olist(folder: str | Path, *, limit: int | None = None) -> AdapterResult:
    """Join the Olist CSV tables into a transaction frame keyed by real customer.

    Uses ``customer_unique_id`` (not ``customer_id``): Olist's ``customer_id``
    is per-order, so grouping on it would create one "customer" per order.
    """
    folder = Path(folder)
    read = lambda name, **kw: pd.read_csv(folder / name, **kw)  # noqa: E731

    orders = read(
        "olist_orders_dataset.csv",
        usecols=["order_id", "customer_id", "order_status", "order_purchase_timestamp"],
    )
    items = read(
        "olist_order_items_dataset.csv",
        usecols=["order_id", "order_item_id", "product_id", "price", "freight_value"],
    )
    customers = read("olist_customers_dataset.csv", usecols=["customer_id", "customer_unique_id"])
    payments = read(
        "olist_order_payments_dataset.csv",
        usecols=["order_id", "payment_type", "payment_installments", "payment_value"],
    )
    reviews = read("olist_order_reviews_dataset.csv", usecols=["order_id", "review_score"])
    products = read("olist_products_dataset.csv", usecols=["product_id", "product_category_name"])
    if (folder / _CATEGORY_TRANSLATION_FILE).exists():
        translation = read(_CATEGORY_TRANSLATION_FILE)
    else:
        translation = pd.DataFrame(
            columns=["product_category_name", "product_category_name_english"]
        )

    df = items.merge(orders, on="order_id", how="inner")
    df = df.merge(customers, on="customer_id", how="left")
    df = df.merge(products, on="product_id", how="left")
    df = df.merge(translation, on="product_category_name", how="left")
    pay_agg = payments.groupby("order_id").agg(
        payment_value=("payment_value", "sum"),
        installments=("payment_installments", "max"),
        n_payment_types=("payment_type", "nunique"),
    )
    review_agg = reviews.groupby("order_id")["review_score"].mean()
    df = df.merge(pay_agg, on="order_id", how="left").merge(
        review_agg.rename("review_score"), on="order_id", how="left"
    )

    df["category"] = (
        df["product_category_name_english"].fillna(df["product_category_name"]).fillna("unknown")
    )
    df["customer_key"] = df["customer_unique_id"].fillna(df["customer_id"])
    df["order_ts"] = pd.to_datetime(df["order_purchase_timestamp"], errors="coerce")

    # Keep purchasable orders; canceled/unavailable orders are returned lines.
    excluded = {"canceled", "unavailable"}
    purchasable = df[~df["order_status"].isin(excluded)].copy()

    transactions = _canonical(
        purchasable,
        InvoiceNo="order_id",
        StockCode="product_id",
        Description="category",
        Quantity="order_item_id",
        InvoiceDate="order_ts",
        UnitPrice="price",
        CustomerID="customer_key",
    )
    transactions["Quantity"] = 1  # each Olist row is one item line
    transactions["Country"] = "Brazil"

    # Customer-level extras from every order (including canceled ones).
    per_order = df.drop_duplicates("order_id")
    extras = (
        per_order.groupby("customer_key")
        .agg(
            olist_orders=("order_id", "nunique"),
            olist_cancelled_ratio=("order_status", lambda s: float((s == "canceled").mean())),
            olist_avg_review=("review_score", "mean"),
            olist_avg_installments=("installments", "mean"),
            olist_avg_payment=("payment_value", "mean"),
        )
        .rename_axis("CustomerID")
    )

    if limit:
        keep = transactions["CustomerID"].drop_duplicates().head(limit)
        transactions = transactions[transactions["CustomerID"].isin(keep)].reset_index(drop=True)

    inventory = {
        "dataset": "olist",
        "source_rows": {
            "orders": len(orders),
            "items": len(items),
            "customers": len(customers),
            "payments": len(payments),
            "reviews": len(reviews),
        },
        "unique_customer_id": int(customers["customer_id"].nunique()),
        "unique_customer_unique_id": int(customers["customer_unique_id"].nunique()),
        "order_status_counts": per_order["order_status"].value_counts().to_dict(),
        "rows_kept": int(len(transactions)),
        "customers_kept": int(transactions["CustomerID"].nunique()),
    }
    return AdapterResult("olist", transactions, extras, inventory)


# ---------------------------------------------------------------------------
# Amazon
# ---------------------------------------------------------------------------
def load_amazon(path: str | Path, *, limit: int | None = None) -> AdapterResult:
    """Map the flat Amazon order-line export onto the canonical schema."""
    df = pd.read_csv(path)
    if limit:
        df = df.head(limit)
    df = df.copy()
    df["OrderDate"] = pd.to_datetime(df["OrderDate"], errors="coerce")

    transactions = _canonical(
        df,
        InvoiceNo="OrderID",
        StockCode="ProductID",
        Description="Category",
        Quantity="Quantity",
        InvoiceDate="OrderDate",
        UnitPrice="UnitPrice",
        CustomerID="CustomerID",
    )
    transactions["Country"] = df["Country"].fillna("UNKNOWN")

    filled = pd.DataFrame(index=df.index)
    for col in ("Discount", "Tax", "ShippingCost", "TotalAmount"):
        if col in df.columns:
            filled[col] = pd.to_numeric(df[col], errors="coerce")
    work = pd.concat([df[["CustomerID", "OrderStatus", "PaymentMethod"]], filled], axis=1)
    extras = (
        work.groupby("CustomerID")
        .agg(
            amazon_cancelled_ratio=("OrderStatus", lambda s: float((s == "Cancelled").mean())),
            amazon_avg_discount=("Discount", "mean"),
            amazon_avg_shipping=("ShippingCost", "mean"),
            amazon_avg_order_value=("TotalAmount", "mean"),
        )
        .rename_axis("CustomerID")
    )

    inventory = {
        "dataset": "amazon",
        "rows": int(len(df)),
        "customers": int(df["CustomerID"].nunique()),
        "order_status_counts": df["OrderStatus"].value_counts().to_dict(),
        "payment_methods": df["PaymentMethod"].value_counts().to_dict(),
        "date_range": [
            str(df["OrderDate"].min().date()),
            str(df["OrderDate"].max().date()),
        ],
        "mapping_note": (
            "Direct map: OrderID->InvoiceNo, ProductID->StockCode, Category->Description, "
            "OrderDate->InvoiceDate, UnitPrice->UnitPrice, CustomerID->CustomerID."
        ),
    }
    return AdapterResult("amazon", transactions, extras, inventory)


# ---------------------------------------------------------------------------
# REES46 clickstream
# ---------------------------------------------------------------------------
_VIEW_SAMPLE_FRACTION = 0.02  # keep 2% of views (all carts and purchases)


def load_rees46(
    path: str | Path,
    *,
    limit: int | None = None,
    chunk_size: int = 1_000_000,
    seed: int = 42,
) -> AdapterResult:
    """Stream the clickstream file in chunks, keeping purchases and a view sample.

    Reading 8.6M rows at once would cost ~2 GB of RAM. We stream in chunks,
    keep every ``purchase`` and ``cart`` event (they are rare) and a fixed 2%
    deterministic sample of ``view`` events, so the behavioural rates
    (conversion, cart abandonment) stay unbiased while memory stays flat.
    """
    path = Path(path)
    rng = np.random.default_rng(seed)
    kept: list[pd.DataFrame] = []
    total = 0
    counts: dict[str, int] = {}
    for chunk in pd.read_csv(
        path,
        usecols=["event_time", "event_type", "product_id", "category_code", "price", "user_id"],
        chunksize=chunk_size,
    ):
        total += len(chunk)
        chunk_counts = chunk["event_type"].value_counts()
        for event, count in chunk_counts.items():
            counts[event] = counts.get(event, 0) + int(count)
        keep_mask = chunk["event_type"].isin(["purchase", "cart"]) | (
            (chunk["event_type"] == "view") & (rng.random(len(chunk)) < _VIEW_SAMPLE_FRACTION)
        )
        kept.append(chunk[keep_mask])

    events = pd.concat(kept, ignore_index=True)
    events["event_time"] = pd.to_datetime(
        events["event_time"].str.replace(" UTC", "", regex=False), errors="coerce"
    )

    purchases = events[events["event_type"] == "purchase"].copy()
    if limit:
        purchases = purchases.head(limit)
    # One invoice per (user, timestamp) so Frequency counts distinct purchases.
    purchases["invoice"] = (
        purchases["user_id"].astype(str) + "-" + purchases["event_time"].astype("int64").astype(str)
    )
    purchases = purchases.drop_duplicates(subset=["invoice", "product_id"])
    purchases = purchases.assign(Quantity=1)

    transactions = _canonical(
        purchases,
        InvoiceNo="invoice",
        StockCode="product_id",
        Description="category_code",
        InvoiceDate="event_time",
        UnitPrice="price",
        CustomerID="user_id",
        Quantity="Quantity",
    )
    transactions["Country"] = "Russia"
    transactions["Description"] = transactions["Description"].fillna("unknown")

    # Behavioural extras computed on the *full* stream (counts are exact).
    ev = events.groupby(["user_id", "event_type"]).size().unstack(fill_value=0)
    for col in ("view", "cart", "purchase"):
        if col not in ev.columns:
            ev[col] = 0
    # Views were sampled: scale the sample back to the full stream.
    views_full = ev["view"] / _VIEW_SAMPLE_FRACTION
    extras = pd.DataFrame(
        {
            "rees46_views": views_full,
            "rees46_carts": ev["cart"],
            "rees46_purchases": ev["purchase"],
            "rees46_conversion_rate": (ev["purchase"] / views_full.clip(lower=1)).clip(0, 1),
            "rees46_cart_abandonment_rate": (1.0 - ev["purchase"] / ev["cart"].clip(lower=1)).clip(
                0, 1
            ),
        },
        index=ev.index.rename("CustomerID"),
    )

    inventory = {
        "dataset": "rees46",
        "total_events": int(total),
        "event_counts": {k: int(v) for k, v in counts.items()},
        "kept_events": int(len(events)),
        "view_sample_fraction": _VIEW_SAMPLE_FRACTION,
        "purchase_rows": int(len(transactions)),
        "customers": int(transactions["CustomerID"].nunique()),
        "mapping_note": (
            "purchase events -> transactions (qty=1, price=UnitPrice); "
            "per-user conversion and cart abandonment added as extras."
        ),
    }
    return AdapterResult("rees46", transactions, extras, inventory)


# ---------------------------------------------------------------------------
# Synthetic Vietnamese marketplace
# ---------------------------------------------------------------------------
def load_vn_marketplace(path: str | Path, *, limit: int | None = None) -> AdapterResult:
    """Map the VN marketplace parquet and add COD / return / double-day extras."""
    df = pd.read_parquet(path)
    if limit:
        df = df.head(limit)
    df = df.copy()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")

    transactions = _canonical(
        df,
        InvoiceNo="order_id",
        StockCode="product_category",
        Description="product_category",
        Quantity="quantity",
        InvoiceDate="order_date",
        UnitPrice="unit_price_vnd",
        CustomerID="customer_id",
    )
    transactions["Country"] = df["region"].fillna("Others")

    orders = df.drop_duplicates("order_id")
    pairs = (
        df.assign(
            is_cod=df["payment_method"].eq("cod").astype(float),
            is_returned=df["order_status"].isin(["returned", "cancelled"]).astype(float),
            is_double=(
                df["order_date"]
                .dt.strftime("%m-%d")
                .isin(["01-01", "09-09", "10-10", "11-11", "12-12"])
            ).astype(float),
            line_value=df["quantity"] * df["unit_price_vnd"],
        )
        .groupby("customer_id")
        .agg(
            vn_cod_ratio=("is_cod", "mean"),
            vn_return_rate=("is_returned", "mean"),
            vn_double_day_ratio=("is_double", "mean"),
            vn_voucher_ratio=("voucher_used", lambda s: float(np.mean(s.astype(bool)))),
            vn_avg_line_value=("line_value", "mean"),
        )
        .rename_axis("CustomerID")
    )

    inventory = {
        "dataset": "vn_marketplace",
        "rows": int(len(df)),
        "orders": int(orders["order_id"].nunique()),
        "customers": int(orders["customer_id"].nunique()),
        "cod_share": float((orders["payment_method"] == "cod").mean()),
        "return_rate": float((orders["order_status"] == "returned").mean()),
        "cancel_rate": float((orders["order_status"] == "cancelled").mean()),
        "date_range": [
            str(orders["order_date"].min().date()),
            str(orders["order_date"].max().date()),
        ],
        "payment_methods": orders["payment_method"].value_counts().to_dict(),
        "regions": orders["region"].value_counts().head(5).to_dict(),
    }
    return AdapterResult("vn_marketplace", transactions.reset_index(drop=True), pairs, inventory)


def inventory_to_json(results: list[AdapterResult], path: str | Path) -> None:
    """Write adapter inventories for the experiment log."""
    payload = {r.name: r.inventory for r in results}
    Path(path).write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
