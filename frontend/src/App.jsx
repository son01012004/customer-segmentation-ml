import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, getToken, pollJob, setToken } from "./api.js";
import ColumnMapping from "./components/ColumnMapping.jsx";
import AlgorithmTable from "./components/AlgorithmTable.jsx";
import SegmentCards from "./components/SegmentCards.jsx";
import MarketingPanel from "./components/MarketingPanel.jsx";
import IngestionPanel from "./components/IngestionPanel.jsx";
import ExportButtons from "./components/ExportButtons.jsx";
import CompareRuns from "./components/CompareRuns.jsx";
import AuditLogPanel from "./components/AuditLogPanel.jsx";
import Login from "./components/Login.jsx";

const ARCHETYPE_COLORS = {
  VIP_CHAMPION: "#7c3aed",
  LOYAL: "#2563eb",
  PROMISING_NEW: "#0891b2",
  AT_RISK: "#d97706",
  HIBERNATING: "#64748b",
  OTHER: "#94a3b8",
};

const TABS = ["Upload & Run", "Results", "Ingestion", "Audit Log"];

export default function App() {
  const [user, setUser] = useState(null);
  const [tab, setTab] = useState("Upload & Run");
  const [datasets, setDatasets] = useState([]);
  const [file, setFile] = useState(null);
  const [mapping, setMapping] = useState({});
  const [budget, setBudget] = useState(10000);
  const [selectedDataset, setSelectedDataset] = useState("");
  const [job, setJob] = useState(null);
  const [result, setResult] = useState(null);
  const [runs, setRuns] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const isAdmin = user?.role === "admin";

  // Restore an existing session on page load.
  useEffect(() => {
    if (!getToken()) return;
    api
      .me()
      .then(setUser)
      .catch(() => setToken(null));
  }, []);

  function handleLogout() {
    setToken(null);
    setUser(null);
    setDatasets([]);
    setResult(null);
    setJob(null);
  }

  const refreshDatasets = useCallback(async () => {
    try {
      const list = await api.listDatasets();
      setDatasets(list);
      if (!selectedDataset && list.length) setSelectedDataset(list[list.length - 1].dataset_id);
    } catch (err) {
      setError(err.message);
    }
  }, [selectedDataset]);

  useEffect(() => {
    if (user) refreshDatasets();
  }, [user, refreshDatasets]);

  useEffect(() => {
    if (!user) return;
    api
      .listResults()
      .then(setRuns)
      .catch(() => setRuns([]));
  }, [user, result]);

  async function handleUpload(event) {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      const uploaded = await api.uploadDataset(file, mapping);
      await refreshDatasets();
      setSelectedDataset(uploaded.dataset_id);
      setFile(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleRun() {
    if (!selectedDataset) return;
    setBusy(true);
    setError("");
    setJob(null);
    setResult(null);
    try {
      const submitted = await api.runJob({
        dataset_id: selectedDataset,
        total_budget: Number(budget),
      });
      setJob(submitted);
      const final = await pollJob(submitted.job_id, { onUpdate: setJob });
      if (final.status === "FAILED") throw new Error(final.error ?? "job failed");
      setResult(await api.getResult(final.run_id));
      setTab("Results");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app">
      {!user && <Login onLogin={setUser} />}
      {user && (
        <>
      <header>
        <h1>Customer Segmentation Dashboard</h1>
        <div className="session">
          <span className={`role-badge ${user.role}`}>{user.role.toUpperCase()}</span>
          <span className="muted">{user.username}</span>
          <button className="secondary" onClick={handleLogout}>
            Logout
          </button>
        </div>
        <nav>
          {TABS.map((name) => (
            <button
              key={name}
              className={tab === name ? "tab active" : "tab"}
              onClick={() => setTab(name)}
            >
              {name}
            </button>
          ))}
        </nav>
      </header>

      {error && <div className="error">{error}</div>}

      {tab === "Upload & Run" && (
        <section className="panel">
          <h2>1. Upload a transaction dataset</h2>
          <form onSubmit={handleUpload}>
            <fieldset disabled={!isAdmin} className="fieldset-reset">
              <input
                type="file"
                accept=".csv,.xlsx,.xls,.parquet,.json"
                onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              />
              <ColumnMapping mapping={mapping} onChange={setMapping} />
              <button type="submit" disabled={busy || !file}>
                {busy ? "Uploading…" : "Upload"}
              </button>
            </fieldset>
            {!isAdmin && <p className="muted">Read-only role: upload is disabled.</p>}
          </form>

          <h2>2. Run segmentation</h2>
          <div className="row">
            <label>
              Dataset
              <select
                value={selectedDataset}
                onChange={(event) => setSelectedDataset(event.target.value)}
              >
                {datasets.map((dataset) => (
                  <option key={dataset.dataset_id} value={dataset.dataset_id}>
                    {dataset.filename} ({dataset.rows} rows)
                  </option>
                ))}
              </select>
            </label>
            <label>
              Marketing budget
              <input
                type="number"
                min="0"
                step="100"
                value={budget}
                onChange={(event) => setBudget(event.target.value)}
              />
            </label>
            <button onClick={handleRun} disabled={busy || !selectedDataset || !isAdmin}>
              Run pipeline
            </button>
          </div>

          {job && (
            <div className={`job ${job.status.toLowerCase()}`}>
              <strong>{job.job_id}</strong> — {job.status} ({job.progress})
              {job.error && <span> · {job.error}</span>}
            </div>
          )}
        </section>
      )}
      {tab === "Results" && (
        <section className="results">
          {!result && <p className="muted">Run the pipeline first to see results here.</p>}
          {result && (
            <>
              <div className="results-head">
                <h2>
                  {result.dataset_name} · k = {result.chosen_k}
                </h2>
                <ExportButtons runId={result.run_id} />
              </div>
              <div className="charts">
                <div className="chart">
                  <h3>Algorithm comparison (silhouette)</h3>
                  <ResponsiveContainer width="100%" height={260}>
                    <BarChart data={result.algorithms}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="algorithm" />
                      <YAxis domain={[-1, 1]} />
                      <Tooltip />
                      <Bar dataKey="silhouette" fill="#2563eb" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <div className="chart">
                  <h3>Segment sizes</h3>
                  <ResponsiveContainer width="100%" height={260}>
                    <PieChart>
                      <Pie
                        data={result.segments}
                        dataKey="size"
                        nameKey="archetype"
                        outerRadius={90}
                        label={(entry) => `${entry.archetype} (${entry.size})`}
                      >
                        {result.segments.map((segment) => (
                          <Cell
                            key={segment.segment_id}
                            fill={ARCHETYPE_COLORS[segment.archetype] ?? "#94a3b8"}
                          />
                        ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <AlgorithmTable rows={result.algorithms} />
              <SegmentCards
                segments={result.segments}
                colors={ARCHETYPE_COLORS}
                runId={result.run_id}
              />
              <MarketingPanel marketing={result.marketing} />
              <CompareRuns runs={runs} initialRunA={result.run_id} />
            </>
          )}
        </section>
      )}

      {tab === "Ingestion" && <IngestionPanel readOnly={!isAdmin} />}
      {tab === "Audit Log" && <AuditLogPanel isAdmin={isAdmin} />}
        </>
      )}
    </div>
  );
}
