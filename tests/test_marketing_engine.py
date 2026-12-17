"""Unit tests for the marketing optimisation engine (MKT-01..MKT-05)."""

from __future__ import annotations

import json

import pytest

from customer_segmentation.marketing.engine import (
    ARCHETYPES,
    BudgetAllocator,
    CampaignPlanner,
    KpiTargeter,
    SegmentArchetype,
    SegmentClassifier,
    SegmentFacts,
    build_marketing_brief,
    classify_segments,
)


def _manifest() -> dict:
    """Small synthetic DEV-06-shaped manifest with 4 segments."""
    return {
        "segment_sizes": [
            {"segment_id": 0, "count": 40, "percentage": 4.0, "is_noise": False},
            {"segment_id": 1, "count": 400, "percentage": 40.0, "is_noise": False},
            {"segment_id": 2, "count": 300, "percentage": 30.0, "is_noise": False},
            {"segment_id": 3, "count": 260, "percentage": 26.0, "is_noise": False},
            {"segment_id": -1, "count": 10, "percentage": 1.0, "is_noise": True},
        ],
        "profiles": [
            # Seg 0: high value, high loyalty -> VIP
            {"segment_id": 0, "feature_name": "Recency", "statistics": {"mean": 5.0}},
            {"segment_id": 0, "feature_name": "Frequency", "statistics": {"mean": 90.0}},
            {"segment_id": 0, "feature_name": "Monetary", "statistics": {"mean": 900.0}},
            # Seg 1: frequent, recent -> LOYAL
            {"segment_id": 1, "feature_name": "Recency", "statistics": {"mean": 20.0}},
            {"segment_id": 1, "feature_name": "Frequency", "statistics": {"mean": 80.0}},
            {"segment_id": 1, "feature_name": "Monetary", "statistics": {"mean": 100.0}},
            # Seg 2: old recency, some value -> AT_RISK / HIBERNATING
            {"segment_id": 2, "feature_name": "Recency", "statistics": {"mean": 400.0}},
            {"segment_id": 2, "feature_name": "Frequency", "statistics": {"mean": 10.0}},
            {"segment_id": 2, "feature_name": "Monetary", "statistics": {"mean": 150.0}},
            # Seg 3: very old, low value -> HIBERNATING
            {"segment_id": 3, "feature_name": "Recency", "statistics": {"mean": 900.0}},
            {"segment_id": 3, "feature_name": "Frequency", "statistics": {"mean": 2.0}},
            {"segment_id": 3, "feature_name": "Monetary", "statistics": {"mean": 20.0}},
        ],
    }


# -- MKT-01 -----------------------------------------------------------------
def test_classifier_scores_are_clamped():
    facts = SegmentFacts(segment_id=0, size=10, size_pct=0.01, monetary_rel=100.0)
    scores = SegmentClassifier().score(facts)
    for name, value in scores.items():
        assert 0.0 <= value <= 1.0, f"{name} out of range: {value}"


def _facts(**kwargs) -> SegmentFacts:
    base = {"segment_id": 0, "size": 100, "size_pct": 0.1}
    base.update(kwargs)
    return SegmentFacts(**base)


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        # value >= .6 and loyalty >= .5
        ({"monetary_rel": 3.0, "frequency_rel": 3.0, "recency_rel": 1.0}, "VIP_CHAMPION"),
        # frequent + fresh, not high value
        ({"monetary_rel": 0.3, "frequency_rel": 3.0, "recency_rel": 1.0}, "LOYAL"),
        # fresh but no history, small segment
        (
            {"monetary_rel": 0.3, "frequency_rel": 0.1, "recency_rel": 1.0, "size_pct": 0.02},
            "PROMISING_NEW",
        ),
        # historically valuable but stale
        ({"monetary_rel": 1.5, "frequency_rel": 0.5, "recency_rel": 4.0}, "AT_RISK"),
        # very stale, low value
        ({"monetary_rel": 0.2, "frequency_rel": 0.1, "recency_rel": 10.0}, "HIBERNATING"),
        # no signal
        ({"monetary_rel": 1.0, "frequency_rel": 0.5, "recency_rel": 1.5, "size_pct": 0.9}, "OTHER"),
    ],
)
def test_classifier_rules(kwargs, expected):
    arch = SegmentClassifier().classify(_facts(**kwargs))
    assert arch.archetype == expected


def test_classify_segments_from_manifest():
    archetypes = classify_segments(_manifest())
    by_id = {a.segment_id: a for a in archetypes}
    assert set(by_id) == {0, 1, 2, 3}  # noise (-1) excluded
    assert by_id[0].archetype == "VIP_CHAMPION"
    assert by_id[1].archetype == "LOYAL"


def test_classifier_excludes_noise_segment():
    archetypes = classify_segments(_manifest())
    assert all(a.segment_id >= 0 for a in archetypes)


def test_classifier_archetypes_are_from_catalogue():
    for arch in classify_segments(_manifest()):
        assert arch.archetype in ARCHETYPES
        assert arch.confidence in {"LOW", "MEDIUM", "HIGH"}


def test_classifier_handles_missing_stats():
    facts = SegmentFacts(segment_id=7, size=1, size_pct=0.001)
    arch = SegmentClassifier().classify(facts)
    assert arch.archetype in ARCHETYPES
    assert arch.segment_id == 7


# -- MKT-02 -----------------------------------------------------------------
def test_campaign_planner_maps_every_archetype():
    planner = CampaignPlanner()
    for name in ARCHETYPES:
        prop = planner.plan(SegmentArchetype(segment_id=0, archetype=name))
        assert prop.channels, name
        assert prop.objective
        assert prop.offer
        assert prop.message_angle


def test_campaign_planner_unknown_archetype_falls_back():
    prop = CampaignPlanner().plan(SegmentArchetype(segment_id=0, archetype="NOT_REAL"))
    assert prop.objective == "nurture"


# -- MKT-03 -----------------------------------------------------------------
def test_budget_allocator_sums_to_total():
    facts = [
        SegmentFacts(segment_id=i, size=s, size_pct=s / 100) for i, s in enumerate([10, 50, 40])
    ]
    archs = [
        SegmentArchetype(segment_id=i, archetype=a)
        for i, a in enumerate(["VIP_CHAMPION", "OTHER", "HIBERNATING"])
    ]
    alloc = BudgetAllocator(total_budget=1000.0).allocate(facts, archs)
    assert pytest.approx(sum(alloc.values()), abs=0.05) == 1000.0


def test_budget_allocator_priority_increases_share():
    facts = [
        SegmentFacts(segment_id=0, size=10, size_pct=0.5),
        SegmentFacts(segment_id=1, size=10, size_pct=0.5),
    ]
    archs = [
        SegmentArchetype(segment_id=0, archetype="VIP_CHAMPION"),
        SegmentArchetype(segment_id=1, archetype="OTHER"),
    ]
    with_priority = BudgetAllocator(total_budget=100.0).allocate(facts, archs)
    size_only = BudgetAllocator(total_budget=100.0, weight_by_priority=False).allocate(facts, archs)
    assert with_priority[0] > size_only[0]
    assert pytest.approx(size_only[0], abs=0.01) == 50.0


def test_budget_allocator_rejects_negative_budget():
    with pytest.raises(ValueError):
        BudgetAllocator(total_budget=-1.0)


# -- MKT-04 -----------------------------------------------------------------
def test_kpi_targeter_returns_business_kpis_with_assumptions():
    targets = KpiTargeter().target(SegmentArchetype(segment_id=0, archetype="AT_RISK"))
    assert targets
    for t in targets:
        assert t["target_uplift"] > 0
        assert "assumption" in t
        assert "silhouette" not in t["kpi"]


def test_kpi_targeter_uses_baselines():
    targets = KpiTargeter(baselines={"reactivation_rate": 0.2}).target(
        SegmentArchetype(segment_id=0, archetype="AT_RISK")
    )
    reactivation = next(t for t in targets if t["kpi"] == "reactivation_rate")
    assert reactivation["baseline"] == 0.2
    assert reactivation["target_value"] == pytest.approx(0.2 * 1.07, abs=1e-3)


# -- MKT-05 -----------------------------------------------------------------
def test_brief_is_non_binding_and_complete():
    brief = build_marketing_brief(_manifest(), total_budget=5000)
    assert brief["status"] == "PROPOSAL"
    assert brief["binding"] is False
    assert brief["n_segments"] == 4
    assert brief["total_budget"] == 5000
    assert pytest.approx(brief["allocated_budget"], abs=0.1) == 5000
    assert sum(brief["archetype_counts"].values()) == 4
    for seg in brief["segments"]:
        assert seg["campaign"]["objective"]
        assert seg["kpi_targets"]
        assert seg["budget"] >= 0


def test_brief_is_json_serialisable():
    brief = build_marketing_brief(_manifest())
    roundtrip = json.loads(json.dumps(brief))
    assert roundtrip["binding"] is False


def test_brief_on_empty_manifest():
    brief = build_marketing_brief({"segment_sizes": [], "profiles": []})
    assert brief["n_segments"] == 0
    assert brief["segments"] == []
