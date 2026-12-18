// Export CSV / Excel buttons for a run (admin and marketer can both export).
import { useState } from "react";
import { api } from "../api.js";

export default function ExportButtons({ runId, archetype, compact = false }) {
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  async function handle(format) {
    setBusy(format);
    setError("");
    try {
      await api.exportResult(runId, format, archetype);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  return (
    <span className={`export-buttons${compact ? " compact" : ""}`}>
      <button
        className="secondary"
        onClick={() => handle("csv")}
        disabled={Boolean(busy)}
        title="CSV (UTF-8 BOM) for Excel"
      >
        {busy === "csv" ? "Exporting…" : "Xuất CSV"}
      </button>
      <button
        className="secondary"
        onClick={() => handle("xlsx")}
        disabled={Boolean(busy)}
        title="Excel workbook"
      >
        {busy === "xlsx" ? "Exporting…" : "Xuất Excel"}
      </button>
      {error && <span className="error inline">Lỗi xuất: {error}</span>}
    </span>
  );
}
