"""Canonical schema definitions for raw and processed customer data.

The canonical raw transaction schema is the *internal* contract used by the
whole pipeline (cleaning, aggregation, feature engineering). Any external
e-commerce dataset is normalised onto it by
:mod:`customer_segmentation.data.schema_mapper` before it enters the
pipeline, so downstream stages never see dataset-specific column names.
"""

from __future__ import annotations

from typing import Final

# Canonical raw transaction columns (internal contract).
# order matters for reports/tests that expect the UCI layout.
RAW_TRANSACTION_COLUMNS: Final[tuple[str, ...]] = (
    "InvoiceNo",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "UnitPrice",
    "CustomerID",
    "Country",
)

# Columns that MUST be present after schema mapping (Country is optional
# metadata and is not part of the Stage B preflight).
REQUIRED_TRANSACTION_COLUMNS: Final[tuple[str, ...]] = (
    "InvoiceNo",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "UnitPrice",
    "CustomerID",
)

# Customer-level feature columns produced by FE-04 / FE-05.
CUSTOMER_FEATURE_COLUMNS: Final[tuple[str, ...]] = (
    "CustomerID",
    "Recency",
    "Frequency",
    "Monetary",
)


def get_raw_transaction_columns() -> tuple[str, ...]:
    """Return the canonical raw transaction columns."""
    return RAW_TRANSACTION_COLUMNS


def get_customer_feature_columns() -> tuple[str, ...]:
    """Return the canonical customer-level feature columns."""
    return CUSTOMER_FEATURE_COLUMNS
