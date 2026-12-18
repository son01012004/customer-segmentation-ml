// Audit log tab: admin sees the trail, marketer gets an explicit lock state.
import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";

const ACTION_COLORS = {
  LOGIN: "ok",
  LOGIN_FAILED: "bad",
  DELETE_DATASET: "bad",
  JOB_FAILED: "bad",
  EXPORT_RESULTS: "info",
};

export default function AuditLogPanel({ isAdmin }) {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");
  const [locked, setLocked] = useState(false);
  const [action, setAction] = useState("");
  const [username, setUsername] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    setLocked(false);
    try {
      setRows(await api.auditLogs({ action: action || undefined, username: username || undefined }));
    } catch (err) {
      if (err.status === 403) setLocked(true);
      else setError(err.message);
    } finally {
      setBusy(false);
    }
  }, [action, username]);

  useEffect(() => {
    if (isAdmin) load();
  }, [isAdmin, load]);

  if (!isAdmin) {
    return (
      <section className="panel">
        <h2>Audit Log</h2>
        <div className="notice warn" data-testid="audit-locked">
          Vai trò <code>marketer</code> không có quyền xem nhật ký hệ thống. API
          <code> GET /api/audit-logs</code> trả về <code>403 Forbidden</code> cho vai trò này.
        </div>
      </section>
    );
  }

  return (
    <section className="panel">
      <h2>Audit Log</h2>
      <div className="row">
        <label>
          Action
          <select value={action} onChange={(event) => setAction(event.target.value)}>
            <option value="">Tất cả</option>
            {[
              "LOGIN",
              "LOGIN_FAILED",
              "UPLOAD_DATASET",
              "DELETE_DATASET",
              "RUN_JOB",
              "JOB_FAILED",
              "EXPORT_RESULTS",
              "TOGGLE_INGESTION",
            ].map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Username
          <input
            value={username}
            placeholder="admin"
            onChange={(event) => setUsername(event.target.value)}
          />
        </label>
        <button onClick={load} disabled={busy}>
          {busy ? "Đang tải…" : "Tải lại"}
        </button>
      </div>
      {locked && <div className="error">403 Forbidden: bạn không có quyền xem audit log.</div>}
      {error && <div className="error">Lỗi tải audit log: {error}</div>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Thời gian</th>
              <th>Người dùng</th>
              <th>Hành động</th>
              <th>Đối tượng</th>
              <th>ID</th>
              <th>Chi tiết</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td>{row.created_at?.replace("T", " ").slice(0, 19)}</td>
                <td>{row.username || "–"}</td>
                <td>
                  <span className={`audit-action ${ACTION_COLORS[row.action] ?? ""}`}>
                    {row.action}
                  </span>
                </td>
                <td>{row.target_type}</td>
                <td className="mono">{row.target_id ?? "–"}</td>
                <td className="mono small">{JSON.stringify(row.details)}</td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={6} className="muted">
                  {busy ? "Đang tải…" : "Chưa có bản ghi."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
