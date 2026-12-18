// Compare two runs: metric deltas, segment shares and drift.
import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api.js";

const METRIC_ORDER = ["Silhouette", "DBI", "CH", "WCSS", "ARI", "Noise %", "Runtime (s)"];

function metricChartData(metrics) {
  // One bar pair per metric, using the first shared algorithm (keeps the chart readable).
  const seen = new Set();
  const rows = [];
  for (const row of metrics) {
    if (seen.has(row.metric)) continue;
    seen.add(row.metric);
    rows.push({ metric: row.metric, run_a: row.run_a, run_b: row.run_b, algorithm: row.algorithm });
  }
  return rows.sort((a, b) => METRIC_ORDER.indexOf(a.metric) - METRIC_ORDER.indexOf(b.metric));
}

export default function CompareRuns({ runs, initialRunA, initialRunB }) {
  const [runA, setRunA] = useState(initialRunA ?? "");
  const [runB, setRunB] = useState(initialRunB ?? "");
  const [comparison, setComparison] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (initialRunA) setRunA(initialRunA);
    if (initialRunB) setRunB(initialRunB);
  }, [initialRunA, initialRunB]);

  async function handleCompare() {
    setBusy(true);
    setError("");
    setComparison(null);
    try {
      setComparison(await api.compareRuns(runA, runB));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const canCompare = runA && runB && runA !== runB && !busy;

  return (
    <div className="compare-runs">
      <h3>So sánh 2 lần chạy</h3>
      <div className="row">
        <label>
          Run A
          <select value={runA} onChange={(event) => setRunA(event.target.value)}>
            <option value="">—</option>
            {runs.map((run) => (
              <option key={run.run_id} value={run.run_id}>
                {run.run_id} · {run.dataset_id} (k={run.chosen_k})
              </option>
            ))}
          </select>
        </label>
        <label>
          Run B
          <select value={runB} onChange={(event) => setRunB(event.target.value)}>
            <option value="">—</option>
            {runs.map((run) => (
              <option key={run.run_id} value={run.run_id}>
                {run.run_id} · {run.dataset_id} (k={run.chosen_k})
              </option>
            ))}
          </select>
        </label>
        <button onClick={handleCompare} disabled={!canCompare}>
          {busy ? "Comparing…" : "Compare"}
        </button>
      </div>
      {error && <div className="error">Lỗi so sánh: {error}</div>}
      {comparison && (
        <>
          <div className={`notice ${comparison.comparable_customers ? "ok" : "warn"}`}>
            {comparison.comparable_customers
              ? "Cùng dataset: có thể so sánh khách hàng (transition matrix bên dưới)."
              : "Khác dataset: khách hàng không giao nhau — chỉ so sánh metric, KHÔNG có transition matrix."}
          </div>
          {comparison.notes.map((note) => (
            <p key={note} className="muted">
              {note}
            </p>
          ))}
          <div className="chart">
            <h4>Metric so sánh (thuật toán: {metricChartData(comparison.metrics)[0]?.algorithm})</h4>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={metricChartData(comparison.metrics)}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="metric" />
                <YAxis />
                <Tooltip />
                <Legend />
                <Bar dataKey="run_a" name="Run A" fill="#2563eb" />
                <Bar dataKey="run_b" name="Run B" fill="#d97706" />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Algorithm</th>
                  <th>Metric</th>
                  <th>Run A</th>
                  <th>Run B</th>
                  <th>Δ (B − A)</th>
                </tr>
              </thead>
              <tbody>
                {comparison.metrics.map((row, index) => (
                  <tr key={`${row.algorithm}-${row.metric}-${index}`}>
                    <td>{row.algorithm}</td>
                    <td>{row.metric}</td>
                    <td>{row.run_a == null ? "–" : Number(row.run_a).toFixed(4)}</td>
                    <td>{row.run_b == null ? "–" : Number(row.run_b).toFixed(4)}</td>
                    <td className={row.delta > 0 ? "delta-up" : row.delta < 0 ? "delta-down" : ""}>
                      {row.delta == null ? "–" : Number(row.delta).toFixed(4)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h4>Phân bố phân khúc (%)</h4>
          <div className="compare-shares">
            {["run_a", "run_b"].map((side) => (
              <div key={side} className="table-wrap">
                <h5>{side === "run_a" ? "Run A" : "Run B"}</h5>
                <table>
                  <thead>
                    <tr>
                      <th>Segment</th>
                      <th>Archetype</th>
                      <th>Customers</th>
                      <th>Share %</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparison.segment_share[side].map((row) => (
                      <tr key={`${side}-${row.segment_id}`}>
                        <td>{row.segment_id}</td>
                        <td>{row.archetype}</td>
                        <td>{row.customers}</td>
                        <td>{row.share_pct}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
          </div>
          {comparison.transition_matrix && (
            <>
              <h4>Transition Matrix (Run A → Run B)</h4>
              <p className="muted">Nguồn: {comparison.transition_source}</p>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Run A seg</th>
                      <th>Run B seg</th>
                      <th>Archetype</th>
                      <th>A cust.</th>
                      <th>B cust.</th>
                      <th>Retained</th>
                      <th>Retention %</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparison.transition_matrix.cells.map((cell) => (
                      <tr key={`${cell.run_a_segment}-${cell.archetype}`}>
                        <td>{cell.run_a_segment ?? "–"}</td>
                        <td>{cell.run_b_segment ?? "–"}</td>
                        <td>{cell.archetype}</td>
                        <td>{cell.run_a_customers}</td>
                        <td>{cell.run_b_customers}</td>
                        <td>{cell.retained_customers}</td>
                        <td>{cell.retention_pct}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
