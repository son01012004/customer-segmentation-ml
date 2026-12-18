"""Customer / campaign list export (CSV with UTF-8 BOM, or XLSX).

One row per segment of a run, with the campaign brief attached:

====================  =====================================================
Column                Meaning
====================  =====================================================
``segment_id``        K-Means cluster index
``archetype``         Rule-based segment label (``VIP_CHAMPION`` ...)
``confidence``        Confidence of the archetype mapping
``customers``         Number of customers in the segment
``share_pct``         Share of the customer base (%)
``budget``            Marketing budget allocated (currency units)
``objective``         Campaign objective
``channels``          Recommended channels (``;``-joined)
``offer``             Offer for the segment
``message_angle``     Copy angle of the campaign
``kpi_targets``       ``kpi:+uplift%`` pairs (``;``-joined)
====================  =====================================================
"""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from typing import Any, Literal

__all__ = ["ExportFormat", "COLUMNS", "build_export", "export_filename", "filter_segments"]

ExportFormat = Literal["csv", "xlsx"]

COLUMNS: tuple[tuple[str, str], ...] = (
    ("segment_id", "Segment"),
    ("archetype", "Archetype"),
    ("confidence", "Confidence"),
    ("customers", "Customers"),
    ("share_pct", "Share (%)"),
    ("budget", "Budget"),
    ("objective", "Objective"),
    ("channels", "Channels"),
    ("offer", "Offer"),
    ("message_angle", "Message angle"),
    ("kpi_targets", "KPI targets"),
)


def _rows(segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for seg in segments:
        kpis = seg.get("kpi_targets") or []
        rows.append(
            {
                "segment_id": seg.get("segment_id"),
                "archetype": seg.get("archetype", ""),
                "confidence": seg.get("confidence", ""),
                "customers": seg.get("size", 0),
                "share_pct": round(float(seg.get("size_pct") or 0.0) * 100, 2),
                "budget": round(float(seg.get("budget") or 0.0), 2),
                "objective": seg.get("campaign_objective", ""),
                "channels": "; ".join(seg.get("channels") or []),
                "offer": seg.get("offer", ""),
                "message_angle": seg.get("message_angle", ""),
                "kpi_targets": "; ".join(
                    f"{k.get('kpi')}:+{float(k.get('target_uplift') or 0) * 100:.0f}%" for k in kpis
                ),
            }
        )
    return rows


def filter_segments(segments: list[dict[str, Any]], archetype: str | None) -> list[dict[str, Any]]:
    """Segments matching ``archetype`` (case-insensitive); all when ``None``."""
    if not archetype:
        return list(segments)
    wanted = archetype.strip().upper()
    return [s for s in segments if str(s.get("archetype", "")).upper() == wanted]


def export_filename(run_id: str, fmt: ExportFormat, archetype: str | None = None) -> str:
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    suffix = f"_{archetype.strip().lower()}" if archetype else ""
    ext = "xlsx" if fmt == "xlsx" else "csv"
    return f"segments_{run_id}{suffix}_{stamp}.{ext}"


def build_export(
    segments: list[dict[str, Any]], fmt: ExportFormat, *, sheet_title: str = "Segments"
) -> bytes:
    """Serialise segments as CSV (``utf-8-sig``) or XLSX bytes."""
    rows = _rows(segments)
    if fmt == "xlsx":
        return _to_xlsx(rows, sheet_title=sheet_title)
    return _to_csv(rows)


def _to_csv(rows: list[dict[str, Any]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=[key for key, _ in COLUMNS], extrasaction="ignore")
    writer.writerow(dict(COLUMNS))
    writer.writerows(rows)
    # UTF-8 BOM so Microsoft Excel on Windows detects the encoding and does
    # not mangle Vietnamese diacritics.
    return buffer.getvalue().encode("utf-8-sig")


def _to_xlsx(rows: list[dict[str, Any]], *, sheet_title: str) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = (sheet_title or "Segments")[:31] or "Segments"
    sheet.append([label for _, label in COLUMNS])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="center")
    for row in rows:
        sheet.append([row.get(key) for key, _ in COLUMNS])
    for index, (key, label) in enumerate(COLUMNS, start=1):
        values = [label] + [str(row.get(key) or "") for row in rows]
        width = min(max(len(v) for v in values) + 2, 60)
        sheet.column_dimensions[get_column_letter(index)].width = max(width, 10)
    sheet.freeze_panes = "A2"
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
