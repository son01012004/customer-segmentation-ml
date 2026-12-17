"""Marketing optimisation engine: MKT-01..MKT-05.

Pipeline
--------
1. **MKT-01 SegmentClassifier** -- from per-segment RFM statistics (means,
   relative to the dataset customer base) assign a :class:`SegmentArchetype`
   using transparent scoring rules.
2. **MKT-02 CampaignPlanner** -- map each archetype to a
   :class:`CampaignProposal` (channel mix, offer, message angle, objective).
3. **MKT-03 BudgetAllocator** -- split a total budget proportionally to
   ``segment_size_weight * archetype_priority`` (or by size only).
4. **MKT-04 KpiTargeter** -- attach KPI targets (business KPIs only, never
   internal clustering metrics) with explicit uplift assumptions.
5. **MKT-05 build_marketing_brief** -- assemble the per-segment briefs plus a
   run-level summary and an assumptions/limitations block.

All outputs are non-binding proposals (``status="PROPOSAL"``,
``binding=False``) for human review. They are not research decisions and are
not written into the DEV-07 research manifest.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any

__all__ = [
    "ARCHETYPES",
    "SegmentArchetype",
    "SegmentFacts",
    "SegmentClassifier",
    "CampaignProposal",
    "CampaignPlanner",
    "BudgetAllocator",
    "KpiTargeter",
    "build_marketing_brief",
    "classify_segments",
]

# Advisory archetype catalogue, ordered from most to least valuable.
ARCHETYPES: tuple[str, ...] = (
    "VIP_CHAMPION",
    "LOYAL",
    "PROMISING_NEW",
    "AT_RISK",
    "HIBERNATING",
    "OTHER",
)

# Retention/engagement weighting used by the budget allocator. These are
# planning assumptions, not measured values.
_ARCHETYPE_PRIORITY: dict[str, float] = {
    "VIP_CHAMPION": 1.0,
    "LOYAL": 0.9,
    "PROMISING_NEW": 0.8,
    "AT_RISK": 0.95,
    "HIBERNATING": 0.6,
    "OTHER": 0.5,
}


@dataclass(frozen=True)
class SegmentFacts:
    """Per-segment RFM evidence extracted from a segmentation manifest."""

    segment_id: int
    size: int
    size_pct: float
    recency_mean: float | None = None
    frequency_mean: float | None = None
    monetary_mean: float | None = None
    recency_rel: float | None = None  # value / population mean (>1 = worse)
    frequency_rel: float | None = None
    monetary_rel: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SegmentArchetype:
    """MKT-01 output for one segment."""

    segment_id: int
    archetype: str
    scores: dict[str, float] = field(default_factory=dict)
    rationale: str = ""
    confidence: str = "LOW"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CampaignProposal:
    """MKT-02 output for one segment."""

    segment_id: int
    archetype: str
    objective: str
    channels: list[str]
    offer: str
    message_angle: str
    urgency: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# MKT-01 -- segment classification
# ---------------------------------------------------------------------------


class SegmentClassifier:
    """Assign an archetype from relative RFM statistics.

    Scoring (0..1 each), using ``*_rel`` = segment mean / population mean:

    - value   = clamp(monetary_rel / 3)
    - loyalty = clamp(frequency_rel / 3)
    - freshness = 1 - clamp((recency_rel - 1) / 4)
    - size    = clamp(size_pct / 0.2)

    Rules (first match wins, on the composite ``s`` below):

    - VIP_CHAMPION : value >= 0.6 and loyalty >= 0.5
    - LOYAL        : loyalty >= 0.5 and freshness >= 0.5
    - PROMISING_NEW: freshness >= 0.6 and size <= 0.8
    - AT_RISK      : value >= 0.3 and freshness <= 0.4
    - HIBERNATING  : freshness <= 0.2
    - OTHER        : otherwise
    """

    @staticmethod
    def _clamp(x: float) -> float:
        return float(min(max(x, 0.0), 1.0))

    def score(self, facts: SegmentFacts) -> dict[str, float]:
        mon = facts.monetary_rel if facts.monetary_rel is not None else 1.0
        freq = facts.frequency_rel if facts.frequency_rel is not None else 1.0
        rec = facts.recency_rel if facts.recency_rel is not None else 1.0
        return {
            "value": self._clamp(mon / 3.0),
            "loyalty": self._clamp(freq / 3.0),
            "freshness": 1.0 - self._clamp((rec - 1.0) / 4.0),
            "size": self._clamp(facts.size_pct / 0.2),
        }

    def classify(self, facts: SegmentFacts) -> SegmentArchetype:
        s = self.score(facts)
        v, loyalty, f = s["value"], s["loyalty"], s["freshness"]
        if v >= 0.6 and loyalty >= 0.5:
            arch, rationale = "VIP_CHAMPION", "High monetary value and high purchase frequency."
        elif loyalty >= 0.5 and f >= 0.5:
            arch, rationale = "LOYAL", "Frequent buyers who purchased recently."
        elif f >= 0.6 and s["size"] <= 0.8:
            arch, rationale = "PROMISING_NEW", "Recent (fresh) buyers with limited history."
        elif v >= 0.3 and f <= 0.4:
            arch, rationale = "AT_RISK", "Historically valuable but not recently active."
        elif f <= 0.2:
            arch, rationale = "HIBERNATING", "Low recency: dormant customers."
        else:
            arch, rationale = "OTHER", "No dominant RFM pattern."
        # Confidence from the margin between the top two scores.
        ordered = sorted((v, loyalty, f), reverse=True)
        margin = ordered[0] - ordered[1]
        confidence = "HIGH" if margin >= 0.3 else ("MEDIUM" if margin >= 0.15 else "LOW")
        return SegmentArchetype(
            segment_id=facts.segment_id,
            archetype=arch,
            scores={k: round(val, 4) for k, val in s.items()},
            rationale=rationale,
            confidence=confidence,
        )

    def classify_all(self, facts: list[SegmentFacts]) -> list[SegmentArchetype]:
        return [self.classify(f) for f in facts]


# ---------------------------------------------------------------------------
# MKT-02 -- campaign planning
# ---------------------------------------------------------------------------

_PLAYBOOK: dict[str, dict[str, Any]] = {
    "VIP_CHAMPION": {
        "objective": "retention_and_advocacy",
        "channels": ["email", "loyalty_app", "dedicated_support"],
        "offer": "Early access to new collections + concierge service",
        "message_angle": "Exclusive recognition: you are one of our top customers",
        "urgency": "low",
    },
    "LOYAL": {
        "objective": "grow_share_of_wallet",
        "channels": ["email", "push", "loyalty_app"],
        "offer": "Tiered bundle: 2+1 on repeat-purchase categories",
        "message_angle": "Members-only bundle based on what you buy most",
        "urgency": "medium",
    },
    "PROMISING_NEW": {
        "objective": "second_purchase",
        "channels": ["email", "push", "sms"],
        "offer": "Welcome-back voucher on the second order",
        "message_angle": "Here is something for your next order",
        "urgency": "medium",
    },
    "AT_RISK": {
        "objective": "reactivation",
        "channels": ["email", "sms", "retargeting_ads"],
        "offer": "Time-limited win-back discount on previously bought items",
        "message_angle": "Your favourites are still waiting for you",
        "urgency": "high",
    },
    "HIBERNATING": {
        "objective": "win_back_or_sunset",
        "channels": ["email", "retargeting_ads"],
        "offer": "Deep discount on a single best-seller",
        "message_angle": "A last invitation before we retire your profile",
        "urgency": "low",
    },
    "OTHER": {
        "objective": "nurture",
        "channels": ["email"],
        "offer": "Editorial content + standard newsletter",
        "message_angle": "Inspiration tailored to your browsing",
        "urgency": "low",
    },
}


class CampaignPlanner:
    """Map archetypes to campaign proposals (MKT-02)."""

    def plan(self, archetype: SegmentArchetype) -> CampaignProposal:
        play = _PLAYBOOK.get(archetype.archetype, _PLAYBOOK["OTHER"])
        return CampaignProposal(
            segment_id=archetype.segment_id,
            archetype=archetype.archetype,
            objective=play["objective"],
            channels=list(play["channels"]),
            offer=play["offer"],
            message_angle=play["message_angle"],
            urgency=play["urgency"],
        )

    def plan_all(self, archetypes: list[SegmentArchetype]) -> list[CampaignProposal]:
        return [self.plan(a) for a in archetypes]


# ---------------------------------------------------------------------------
# MKT-03 -- budget allocation
# ---------------------------------------------------------------------------


class BudgetAllocator:
    """Split a budget proportionally to size and archetype priority."""

    def __init__(self, *, total_budget: float, weight_by_priority: bool = True) -> None:
        if total_budget < 0:
            raise ValueError(f"total_budget must be >= 0; got {total_budget}.")
        self.total_budget = float(total_budget)
        self.weight_by_priority = weight_by_priority

    def allocate(
        self, facts: list[SegmentFacts], archetypes: list[SegmentArchetype]
    ) -> dict[int, float]:
        by_id = {a.segment_id: a for a in archetypes}
        weights: dict[int, float] = {}
        for f in facts:
            arch = by_id.get(f.segment_id)
            priority = _ARCHETYPE_PRIORITY.get(arch.archetype, 0.5) if arch else 0.5
            weight = max(f.size, 1)
            if self.weight_by_priority:
                weight *= priority
            weights[f.segment_id] = weight
        total = sum(weights.values()) or 1.0
        return {sid: round(self.total_budget * w / total, 2) for sid, w in weights.items()}


# ---------------------------------------------------------------------------
# MKT-04 -- KPI targeting
# ---------------------------------------------------------------------------

_KPI_BY_ARCHETYPE: dict[str, dict[str, float]] = {
    # kpi name -> assumed relative uplift (planning assumption, not measured)
    "VIP_CHAMPION": {"retention_rate": 0.05, "repeat_rate": 0.03, "average_order_value": 0.02},
    "LOYAL": {"retention_rate": 0.04, "repeat_rate": 0.06, "average_order_value": 0.03},
    "PROMISING_NEW": {"second_purchase_rate": 0.08, "repeat_rate": 0.05},
    "AT_RISK": {"reactivation_rate": 0.07, "retention_rate": 0.03},
    "HIBERNATING": {"reactivation_rate": 0.03},
    "OTHER": {"engagement_rate": 0.02},
}


class KpiTargeter:
    """Attach business KPI targets (MKT-04).

    The baselines are planning placeholders (0.0) unless the caller supplies
    measured baselines; the uplift values are explicit assumptions.
    """

    def __init__(self, *, baselines: dict[str, float] | None = None) -> None:
        self.baselines = dict(baselines or {})

    def target(self, archetype: SegmentArchetype) -> list[dict[str, Any]]:
        out = []
        for kpi, uplift in _KPI_BY_ARCHETYPE.get(archetype.archetype, {}).items():
            base = self.baselines.get(kpi, 0.0)
            out.append(
                {
                    "kpi": kpi,
                    "baseline": base,
                    "target_uplift": uplift,
                    "target_value": round(base * (1 + uplift) if base else uplift, 4),
                    "assumption": "relative uplift is a planning assumption, not measured",
                }
            )
        return out


# ---------------------------------------------------------------------------
# MKT-05 -- brief assembly
# ---------------------------------------------------------------------------


def _extract_segment_facts(segmentation_manifest_data: dict[str, Any]) -> list[SegmentFacts]:
    """Build :class:`SegmentFacts` from a DEV-06 segmentation manifest."""
    sizes: dict[int, tuple[int, float]] = {}
    for entry in segmentation_manifest_data.get("segment_sizes", []) or []:
        if entry.get("is_noise"):
            continue
        sid = int(entry["segment_id"])
        if sid < 0:
            continue
        sizes[sid] = (int(entry["count"]), float(entry.get("percentage", 0.0)) / 100.0)

    # Per-segment mean statistics from the profiles block.
    stats: dict[int, dict[str, float]] = {}
    for prof in segmentation_manifest_data.get("profiles", []) or []:
        sid = int(prof["segment_id"])
        feature = prof.get("feature_name")
        mean = (prof.get("statistics") or {}).get("mean")
        if feature in {"Recency", "Frequency", "Monetary"} and mean is not None:
            stats.setdefault(sid, {})[feature] = float(mean)

    # Population means (weighted by segment size) as the normalisation base.
    pop: dict[str, float] = {}
    total = sum(c for c, _ in sizes.values()) or 1
    for feature in ("Recency", "Frequency", "Monetary"):
        num = 0.0
        den = 0
        for sid, (count, _pct) in sizes.items():
            if feature in stats.get(sid, {}):
                num += stats[sid][feature] * count
                den += count
        pop[feature] = num / den if den else float("nan")

    facts: list[SegmentFacts] = []
    for sid, (count, _pct) in sorted(sizes.items()):
        st = stats.get(sid, {})

        def _rel(feature: str, _st: dict[str, float] = st) -> float | None:
            if feature not in _st:
                return None
            base = pop.get(feature, float("nan"))
            if base is None or math.isnan(base) or base == 0:
                return 1.0
            return _st[feature] / base

        facts.append(
            SegmentFacts(
                segment_id=sid,
                size=count,
                size_pct=count / total,
                recency_mean=st.get("Recency"),
                frequency_mean=st.get("Frequency"),
                monetary_mean=st.get("Monetary"),
                recency_rel=_rel("Recency"),
                frequency_rel=_rel("Frequency"),
                monetary_rel=_rel("Monetary"),
            )
        )
    return facts


def classify_segments(segmentation_manifest_data: dict[str, Any]) -> list[SegmentArchetype]:
    """Convenience: extract facts from a manifest and classify (MKT-01)."""
    facts = _extract_segment_facts(segmentation_manifest_data)
    return SegmentClassifier().classify_all(facts)


def build_marketing_brief(
    segmentation_manifest_data: dict[str, Any],
    *,
    total_budget: float = 10_000.0,
    baselines: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Assemble the full MKT-01..MKT-05 brief (non-binding proposal).

    Returns a JSON-serialisable dict with per-segment entries and a run-level
    summary. ``status="PROPOSAL"`` and ``binding=False`` are always set.
    """
    facts = _extract_segment_facts(segmentation_manifest_data)
    archetypes = SegmentClassifier().classify_all(facts)
    proposals = CampaignPlanner().plan_all(archetypes)
    budgets = BudgetAllocator(total_budget=total_budget).allocate(facts, archetypes)
    targeter = KpiTargeter(baselines=baselines)

    facts_by_id = {f.segment_id: f for f in facts}
    entries = []
    for arch, prop in zip(archetypes, proposals, strict=True):
        fact = facts_by_id[arch.segment_id]
        entries.append(
            {
                "segment_id": arch.segment_id,
                "segment_size": fact.size,
                "segment_size_pct": round(fact.size_pct, 4),
                "archetype": arch.archetype,
                "confidence": arch.confidence,
                "rationale": arch.rationale,
                "scores": arch.scores,
                "campaign": prop.to_dict(),
                "budget": budgets.get(arch.segment_id, 0.0),
                "kpi_targets": targeter.target(arch),
            }
        )

    archetype_counts: dict[str, int] = {}
    for arch in archetypes:
        archetype_counts[arch.archetype] = archetype_counts.get(arch.archetype, 0) + 1

    return {
        "status": "PROPOSAL",
        "binding": False,
        "n_segments": len(entries),
        "total_budget": total_budget,
        "allocated_budget": round(sum(budgets.values()), 2),
        "archetype_counts": archetype_counts,
        "segments": entries,
        "assumptions": [
            "Archetype names are advisory business labels, not research decisions.",
            "KPI uplifts are planning assumptions, not measured outcomes.",
            "Budget split uses size x archetype priority weights.",
            "This brief is not part of the DEV-07 research manifest.",
        ],
        "limitations": [
            "RFM statistics come from post-preprocessing (scaled) profiles; "
            "relative comparisons are valid, absolute values are not in business units.",
            "No causal claim: campaigns are hypotheses to be A/B tested.",
        ],
    }
