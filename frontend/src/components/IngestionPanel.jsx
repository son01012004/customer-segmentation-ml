import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";

// Enable/disable the automated ingestion scheduler (watch folder or mock API).
// With ``readOnly`` (marketer role) the controls are disabled.
export default function IngestionPanel({ readOnly = false }) {
  const [connector, setConnector] = useState("watch_folder");
  const [sourcePath, setSourcePath] = useState("");
  const [interval, setIntervalSeconds] = useState(3600);
  const [status, setStatus] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      setStatus(await api.ingestionStatus());
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  async function toggle(action) {
    setError("");
    setMessage("");
    try {
      const response = await api.scheduleIngestion({
        action,
        connector,
        source_path: sourcePath || null,
        interval_seconds: Number(interval),
      });
      setMessage(
        `${action} → ${response.job_id} (enabled=${response.enabled}, batches=${response.batches}, backend=${response.backend})`
      );
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section className="panel">
      <h2>Automated ingestion</h2>
      <p className="muted">
        Periodically pull new transactions into the Parquet lake (SHA-256 deduplicated).
      </p>
      <div className="row">
        <label>
          Connector
          <select value={connector} onChange={(event) => setConnector(event.target.value)}>
            <option value="watch_folder">watch folder</option>
            <option value="mock_api">mock API</option>
          </select>
        </label>
        <label>
          Source path
          <input
            placeholder="/path/to/inbox"
            value={sourcePath}
            onChange={(event) => setSourcePath(event.target.value)}
          />
        </label>
        <label>
          Interval (s)
          <input
            type="number"
            min="1"
            value={interval}
            onChange={(event) => setIntervalSeconds(event.target.value)}
          />
        </label>
      </div>
      <div className="row">
        <button onClick={() => toggle("enable")} disabled={readOnly}>
          Enable
        </button>
        <button className="secondary" onClick={() => toggle("disable")} disabled={readOnly}>
          Disable
        </button>
      </div>
      {readOnly && <p className="muted">Read-only role: ingestion controls are disabled.</p>}
      {message && <div className="ok">{message}</div>}
      {error && <div className="error">{error}</div>}
      {status && (
        <pre className="status">{JSON.stringify(status, null, 2)}</pre>
      )}
    </section>
  );
}
