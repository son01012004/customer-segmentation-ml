"""Schema-mapping adapter for heterogeneous e-commerce transaction datasets.

Every downstream stage of the pipeline speaks the *canonical* raw schema
(:data:`customer_segmentation.data.schema.RAW_TRANSACTION_COLUMNS`). This
module is the single boundary where an arbitrary external dataset is
normalised onto that schema, so no cleaning/aggregation/feature code ever
hardcodes a dataset-specific column name at the *interface* level.

Two ways to describe a mapping:

1. **Explicit mapping** (highest priority) -- a dict
   ``{canonical_name: source_name}``. Missing canonical fields may be
   omitted or mapped to ``None``.
2. **Alias detection** -- when no explicit mapping is given for a field,
   :data:`DEFAULT_ALIASES` is searched (case/space/underscore insensitive).

Derived fields
--------------
Some canonical fields can be computed when the source lacks them:

- ``InvoiceNo`` <- ``transaction_id`` alias, else synthesised per row.
- ``StockCode`` <- ``category`` / ``description`` alias, else ``"UNKNOWN"``.
- ``Description`` <- ``category`` alias, else ``StockCode`` value.
- ``UnitPrice`` <- ``revenue`` / ``total_amount`` / ``line_total`` divided
  by ``Quantity`` when a revenue column exists.

The mapper never mutates the input frame; it always returns a copy.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import pandas as pd

from customer_segmentation.data.schema import (
    RAW_TRANSACTION_COLUMNS,
    REQUIRED_TRANSACTION_COLUMNS,
)

__all__ = [
    "DEFAULT_ALIASES",
    "ColumnMappingError",
    "MappingReport",
    "SchemaMapper",
    "load_mapping_config",
]

# Canonical field -> ordered list of accepted source aliases.
# Matching is case-insensitive and ignores spaces / underscores / dashes.
DEFAULT_ALIASES: Final[dict[str, tuple[str, ...]]] = {
    "InvoiceNo": (
        "invoiceno",
        "invoice",
        "invoice_id",
        "invoice_number",
        "transaction_id",
        "order_id",
        "order_number",
        "orderid",
        "receipt_id",
        "bill_id",
    ),
    "StockCode": (
        "stockcode",
        "stock_code",
        "product_id",
        "productid",
        "sku",
        "item_id",
        "article_id",
        "product_code",
        "category",
    ),
    "Description": (
        "description",
        "product_name",
        "product_description",
        "item_description",
        "category",
        "category_name",
    ),
    "Quantity": (
        "quantity",
        "qty",
        "units",
        "item_count",
        "purchased_quantity",
        "order_items",
    ),
    "InvoiceDate": (
        "invoicedate",
        "invoice_date",
        "timestamp",
        "order_date",
        "purchase_date",
        "event_time",
        "datetime",
        "date",
        "order_purchase_timestamp",
    ),
    "UnitPrice": (
        "unitprice",
        "unit_price",
        "price",
        "item_price",
        "product_price",
        "payment_value",
    ),
    "CustomerID": (
        "customerid",
        "customer_id",
        "customer",
        "user_id",
        "client_id",
        "buyer_id",
        "member_id",
        "customer_unique_id",
    ),
    "Country": (
        "country",
        "customer_country",
        "ship_country",
        "country_name",
    ),
}

# Revenue-like source columns usable to derive UnitPrice.
_REVENUE_ALIASES: Final[tuple[str, ...]] = (
    "revenue",
    "total_amount",
    "line_total",
    "line_revenue",
    "amount",
    "order_value",
    "payment_value",
    "total_price",
)

_REQUIRED: Final[tuple[str, ...]] = REQUIRED_TRANSACTION_COLUMNS


class ColumnMappingError(ValueError):
    """Raised when a dataset cannot be mapped onto the canonical schema."""


def _normalise(name: str) -> str:
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


@dataclass(frozen=True)
class MappingReport:
    """Result of a schema mapping: which canonical fields came from where."""

    resolved: dict[str, str]  # canonical -> source column (or "<derived>")
    derived: dict[str, str] = field(default_factory=dict)
    dropped_columns: tuple[str, ...] = ()
    extra_columns: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "resolved": dict(self.resolved),
            "derived": dict(self.derived),
            "dropped_columns": list(self.dropped_columns),
            "extra_columns": list(self.extra_columns),
        }


class SchemaMapper:
    """Normalise a transaction DataFrame onto the canonical raw schema."""

    def __init__(self, mapping: dict[str, str | None] | None = None) -> None:
        self.mapping: dict[str, str | None] = dict(mapping or {})

    # -- alias detection ---------------------------------------------------
    def _detect(self, columns: list[str], canonical: str) -> str | None:
        if canonical in self.mapping:
            target = self.mapping[canonical]
            if target is None:
                return None
            if target not in columns:
                raise ColumnMappingError(
                    f"explicit mapping for {canonical!r} points to {target!r} "
                    f"which is not in the dataset columns {columns}."
                )
            return target
        normalised = {_normalise(c): c for c in columns}
        for alias in DEFAULT_ALIASES.get(canonical, ()):
            hit = normalised.get(_normalise(alias))
            if hit is not None:
                return hit
        return None

    # -- main entry --------------------------------------------------------
    def map_dataframe(
        self, df: pd.DataFrame, *, strict: bool = True
    ) -> tuple[pd.DataFrame, MappingReport]:
        """Return ``(canonical_df, report)``.

        Parameters
        ----------
        df : pandas.DataFrame
            Raw source frame (never mutated).
        strict : bool
            When True (default) raise :class:`ColumnMappingError` if a
            required canonical column cannot be resolved or derived.
        """
        if not isinstance(df, pd.DataFrame):
            raise ColumnMappingError(f"expected a pandas DataFrame; got {type(df).__name__}.")
        columns = [str(c) for c in df.columns]
        source = df.copy()
        source.columns = columns

        resolved: dict[str, str] = {}
        derived: dict[str, str] = {}
        out = pd.DataFrame(index=source.index)

        for canonical in RAW_TRANSACTION_COLUMNS:
            src = self._detect(columns, canonical)
            if src is not None:
                out[canonical] = source[src]
                resolved[canonical] = src

        # -- derived fallbacks --------------------------------------------
        if "InvoiceNo" not in out.columns:
            out["InvoiceNo"] = [f"SYN{i:08d}" for i in range(len(out))]
            derived["InvoiceNo"] = "synthesised row id"

        if "StockCode" not in out.columns:
            desc = out["Description"] if "Description" in out.columns else None
            out["StockCode"] = desc.astype("string") if desc is not None else "UNKNOWN"
            derived["StockCode"] = "from Description" if desc is not None else "constant"

        if "Description" not in out.columns:
            out["Description"] = out["StockCode"].astype("string")
            derived["Description"] = "from StockCode"

        if "CustomerID" not in out.columns:
            out["CustomerID"] = pd.NA
            derived["CustomerID"] = "missing (all NA)"

        # UnitPrice can be derived from a revenue column / Quantity.
        if "UnitPrice" not in out.columns:
            rev_src = self._detect_revenue(columns)
            if rev_src is not None and "Quantity" in out.columns:
                qty = pd.to_numeric(out["Quantity"], errors="coerce")
                rev = pd.to_numeric(source[rev_src], errors="coerce")
                out["UnitPrice"] = rev / qty.where(qty != 0)
                derived["UnitPrice"] = f"{rev_src} / Quantity"
            else:
                out["UnitPrice"] = pd.NA
                derived["UnitPrice"] = "missing (all NA)"

        # Quantity / InvoiceDate: if still missing, fill NA (strict check below).
        if "Quantity" not in out.columns:
            out["Quantity"] = pd.NA
        if "InvoiceDate" not in out.columns:
            out["InvoiceDate"] = pd.NaT

        # Country is metadata: default to a constant when absent.
        if "Country" not in out.columns:
            out["Country"] = "UNKNOWN"

        # Canonical column order first, then any extra source columns.
        ordered = list(RAW_TRANSACTION_COLUMNS)
        extras = tuple(c for c in columns if c not in resolved.values())
        canonical_df = out[ordered]
        report = MappingReport(
            resolved=resolved,
            derived=derived,
            extra_columns=extras,
        )

        if strict:
            hard_missing = [c for c in _REQUIRED if c not in resolved and c not in derived]
            # Quantity / InvoiceDate filled with NA are counted as missing
            # when every value is NA (an empty column is not usable).
            for c in ("Quantity", "InvoiceDate"):
                if c not in hard_missing and canonical_df[c].isna().all():
                    hard_missing.append(c)
            if hard_missing:
                raise ColumnMappingError(
                    "cannot map required canonical columns "
                    f"{sorted(set(hard_missing))}; dataset columns were {columns}. "
                    "Provide an explicit mapping or a dataset with recognised aliases."
                )
        return canonical_df, report

    def _detect_revenue(self, columns: list[str]) -> str | None:
        normalised = {_normalise(c): c for c in columns}
        for alias in _REVENUE_ALIASES:
            hit = normalised.get(_normalise(alias))
            if hit is not None:
                return hit
        return None


def load_mapping_config(path: str | Path) -> SchemaMapper:
    """Load a :class:`SchemaMapper` from a YAML mapping file.

    Expected layout::

        column_mapping:
          customer_id: CustomerID
          transaction_id: InvoiceNo
          timestamp: InvoiceDate
          quantity: Quantity
          unit_price: UnitPrice
          category: Description
    """
    import yaml

    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    raw_mapping = data.get("column_mapping", data)
    if not isinstance(raw_mapping, dict):
        raise ColumnMappingError(
            f"column_mapping must be a dict; got {type(raw_mapping).__name__}."
        )
    # Config keys are source-role names (customer_id, ...). Translate them to
    # canonical names via DEFAULT_ALIASES so users can write either form.
    canonical_by_role = {
        alias: canonical
        for canonical, aliases in DEFAULT_ALIASES.items()
        for alias in (_normalise(a) for a in aliases)
    }
    canonical_by_role.update({_normalise(c): c for c in RAW_TRANSACTION_COLUMNS})

    mapping: dict[str, str | None] = {}
    for role, source in raw_mapping.items():
        canonical = canonical_by_role.get(_normalise(role), role)
        mapping[canonical] = None if source is None else str(source)
    return SchemaMapper(mapping)
