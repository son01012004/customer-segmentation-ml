"""Marketing optimisation engine (MKT-01..MKT-05, non-binding layer).

This package turns segmentation evidence (per-segment RFM statistics) into
*decision-support* campaign briefs:

- MKT-01 :class:`SegmentClassifier`   -- data-driven segment archetype
- MKT-02 :class:`CampaignPlanner`      -- channel / offer / message per archetype
- MKT-03 :class:`BudgetAllocator`      -- proportional budget split
- MKT-04 :class:`KpiTargeter`          -- KPI targets with uplift assumptions
- MKT-05 :func:`build_marketing_brief` -- assembles everything + audit trail

Research-integrity boundary
---------------------------
These outputs are *recommendations for human review*, never research
decisions. They are deliberately kept OUT of the DEV-07 research manifest so
that no business label leaks into research evidence. Every brief carries
``status="PROPOSAL"``, a ``binding=False`` flag and an ``assumptions`` list.
Archetype names (VIP/Champions, Loyal, ...) are advisory labels, not
methodology decisions (AGENTS.md §2.5, §2.10).
"""

from customer_segmentation.marketing.engine import (
    ARCHETYPES,
    BudgetAllocator,
    CampaignPlanner,
    CampaignProposal,
    KpiTargeter,
    SegmentArchetype,
    SegmentClassifier,
    SegmentFacts,
    build_marketing_brief,
    classify_segments,
)

__all__ = [
    "ARCHETYPES",
    "BudgetAllocator",
    "CampaignPlanner",
    "CampaignProposal",
    "KpiTargeter",
    "SegmentArchetype",
    "SegmentClassifier",
    "SegmentFacts",
    "build_marketing_brief",
    "classify_segments",
]
