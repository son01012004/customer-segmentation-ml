// One card per segment: archetype, size, budget and KPI targets.
import ExportButtons from "./ExportButtons.jsx";

export default function SegmentCards({ segments, colors, runId }) {
  return (
    <div className="segments">
      <h3>Segments &amp; campaigns</h3>
      <div className="segment-grid">
        {segments.map((segment) => (
          <article
            key={segment.segment_id}
            className="segment-card"
            style={{ borderLeftColor: colors[segment.archetype] ?? "#94a3b8" }}
          >
            <header>
              <span className="archetype">{segment.archetype}</span>
              <span className={`confidence ${segment.confidence.toLowerCase()}`}>
                {segment.confidence}
              </span>
            </header>
            <p className="muted">
              Segment {segment.segment_id} · {segment.size} customers (
              {(segment.size_pct * 100).toFixed(2)}%)
            </p>
            {runId && <ExportButtons runId={runId} archetype={segment.archetype} compact />}
            <p>
              <strong>Budget:</strong> {segment.budget.toFixed(2)}
            </p>
            <p>
              <strong>Objective:</strong> {segment.campaign_objective}
            </p>
            <p>
              <strong>Channels:</strong> {segment.channels.join(", ")}
            </p>
            <p>
              <strong>Offer:</strong> {segment.offer}
            </p>
            <p className="message">“{segment.message_angle}”</p>
            {segment.kpi_targets.length > 0 && (
              <ul className="kpis">
                {segment.kpi_targets.map((kpi) => (
                  <li key={kpi.kpi}>
                    {kpi.kpi}: +{(kpi.target_uplift * 100).toFixed(0)}%
                  </li>
                ))}
              </ul>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}
