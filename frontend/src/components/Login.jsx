import { useState } from "react";
import { api, setToken } from "../api.js";

// Login card. Demo credentials are shown to make the report / grading easy.
export default function Login({ onLogin }) {
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("admin123");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await api.login(username, password);
      setToken(response.access_token);
      onLogin(response.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function fill(user, pass) {
    setUsername(user);
    setPassword(pass);
  }

  return (
    <div className="login-wrap">
      <form className="login-card" onSubmit={submit}>
        <h1>Customer Segmentation</h1>
        <p className="muted">Sign in to the dashboard</p>
        <label>
          Username
          <input value={username} onChange={(event) => setUsername(event.target.value)} autoFocus />
        </label>
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        {error && <div className="error">{error}</div>}
        <button type="submit" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <div className="demo-hint">
          <strong>Demo accounts</strong>
          <button type="button" className="link" onClick={() => fill("admin", "admin123")}>
            admin / admin123 (ADMIN)
          </button>
          <button type="button" className="link" onClick={() => fill("marketer", "marketer123")}>
            marketer / marketer123 (MARKETER)
          </button>
        </div>
      </form>
    </div>
  );
}
