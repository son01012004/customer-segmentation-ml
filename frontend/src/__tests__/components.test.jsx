import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import AlgorithmTable from "../components/AlgorithmTable.jsx";
import MarketingPanel from "../components/MarketingPanel.jsx";
import SegmentCards from "../components/SegmentCards.jsx";

const algorithmRow = {
  dataset: "demo",
  algorithm: "kmeans",
  status: "SUCCESS",
  n_samples: 100,
  n_features: 14,
  n_clusters: 3,
  n_noise: 0,
  noise_ratio: 0,
  silhouette: 0.412,
  davies_bouldin: 1.2,
  calinski_harabasz: 88.1,
  wcss: 1200.5,
  ari_stability: 0.91,
  ami_stability: 0.88,
  runtime_seconds: 1.5,
  peak_memory_mb: 42,
  etl_peak_memory_mb: 12,
  eps: null,
  min_samples: null,
  pca_components: null,
  note: "",
};

describe("AlgorithmTable", () => {
  it("renders a row per algorithm with formatted metrics", () => {
    render(<AlgorithmTable rows={[algorithmRow]} />);
    expect(screen.getByText("kmeans")).toBeTruthy();
    expect(screen.getByText("0.412")).toBeTruthy();
    expect(screen.getByText("0.0%")).toBeTruthy();
  });
});

describe("SegmentCards", () => {
  it("renders archetype, offer and KPI targets", () => {
    render(
      <SegmentCards
        colors={{ VIP_CHAMPION: "#7c3aed" }}
        segments={[
          {
            segment_id: 0,
            size: 12,
            size_pct: 0.1,
            archetype: "VIP_CHAMPION",
            confidence: "HIGH",
            budget: 100,
            campaign_objective: "retention_and_advocacy",
            channels: ["email"],
            offer: "Concierge service",
            message_angle: "You are a top customer",
            kpi_targets: [{ kpi: "retention_rate", target_uplift: 0.05 }],
          },
        ]}
      />
    );
    expect(screen.getByText("VIP_CHAMPION")).toBeTruthy();
    expect(screen.getByText("Concierge service")).toBeTruthy();
    expect(screen.getByText(/retention_rate: \+5%/)).toBeTruthy();
  });
});

describe("MarketingPanel", () => {
  it("shows the PROPOSAL badge and assumptions", () => {
    render(
      <MarketingPanel
        marketing={{
          status: "PROPOSAL",
          binding: false,
          total_budget: 100,
          allocated_budget: 100,
          assumptions: ["assumption one"],
          limitations: ["limitation one"],
        }}
      />
    );
    expect(screen.getByText("PROPOSAL")).toBeTruthy();
    expect(screen.getByText("binding: false")).toBeTruthy();
    expect(screen.getByText("assumption one")).toBeTruthy();
  });
});
