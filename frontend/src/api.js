// Thin API client for the FastAPI backend.
//
// The JWT is kept in memory (module state) and mirrored to sessionStorage so a
// page reload keeps the session. Every request automatically carries
// `Authorization: Bearer <token>` when a token is set.

const BASE = import.meta.env.VITE_API_BASE ?? "/api";
const STORAGE_KEY = "cs_dashboard_token";

let authToken = globalThis.sessionStorage?.getItem(STORAGE_KEY) ?? null;

export function setToken(token) {
  authToken = token;
  if (token) globalThis.sessionStorage?.setItem(STORAGE_KEY, token);
  else globalThis.sessionStorage?.removeItem(STORAGE_KEY);
}

export function getToken() {
  return authToken;
}

async function request(path, options = {}) {
  const headers = { ...(options.headers ?? {}) };
  if (authToken) headers.Authorization = `Bearer ${authToken}`;
  const response = await fetch(`${BASE}${path}`, { ...options, headers });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      if (body.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep the status text */
    }
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  if (response.status === 204) return null;
  return response.json();
}

// Download a binary/CSV export: the endpoint needs the bearer token, so the
// file is fetched as a blob and handed to the browser via a temporary link.
async function download(path, fallbackName) {
  const headers = {};
  if (authToken) headers.Authorization = `Bearer ${authToken}`;
  const response = await fetch(`${BASE}${path}`, { headers });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      if (body.detail) detail = body.detail;
    } catch {
      /* keep the status text */
    }
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = /filename="?([^";]+)"?/.exec(disposition);
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = match ? match[1] : fallbackName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  return link.download;
}

export const api = {
  health: () => request("/health"),
  login: (username, password) =>
    request("/auth/login/json", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    }),
  me: () => request("/auth/me"),
  listDatasets: () => request("/datasets"),
  deleteDataset: (datasetId) => request(`/datasets/${datasetId}`, { method: "DELETE" }),
  uploadDataset: (file, columnMapping) => {
    const form = new FormData();
    form.append("file", file);
    if (columnMapping && Object.keys(columnMapping).length > 0) {
      form.append("column_mapping", JSON.stringify(columnMapping));
    }
    return request("/datasets/upload", { method: "POST", body: form });
  },
  runJob: (payload) =>
    request("/jobs/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  jobStatus: (jobId) => request(`/jobs/${jobId}`),
  getResult: (runId) => request(`/results/${runId}`),
  listResults: () => request("/results"),
  exportResult: (runId, format = "csv", archetype) => {
    const query = new URLSearchParams({ format });
    if (archetype) query.set("archetype", archetype);
    return download(`/results/${runId}/export?${query}`, `segments_${runId}.${format}`);
  },
  compareRuns: (runA, runB) =>
    request(`/runs/compare?${new URLSearchParams({ run_a: runA, run_b: runB })}`),
  auditLogs: ({ limit = 100, action, username } = {}) => {
    const query = new URLSearchParams({ limit: String(limit) });
    if (action) query.set("action", action);
    if (username) query.set("username", username);
    return request(`/audit-logs?${query}`);
  },
  scheduleIngestion: (payload) =>
    request("/ingestion/schedule", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  ingestionStatus: () => request("/ingestion/status"),
};

export async function pollJob(jobId, { intervalMs = 1500, timeoutMs = 600000, onUpdate } = {}) {
  const deadline = Date.now() + timeoutMs;
  for (;;) {
    const status = await api.jobStatus(jobId);
    if (onUpdate) onUpdate(status);
    if (status.status === "SUCCEEDED" || status.status === "FAILED") return status;
    if (Date.now() > deadline) throw new Error("timed out waiting for the job");
    await new Promise((resolve) => setTimeout(resolve, intervalMs));
  }
}
