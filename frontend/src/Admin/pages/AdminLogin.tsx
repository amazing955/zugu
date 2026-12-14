import { useState } from "react";
import type { FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { Bike } from "lucide-react";
import { useAdminAuth } from "../context/AdminAuthContext";

export function AdminLogin() {
  const { login, user, loading } = useAdminAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  if (!loading && user) return <Navigate to="/admin" replace />;
  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await login(username, password);
      navigate("/admin", { replace: true });
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Login failed.");
    }
  }
  return (
    <main className="admin-login">
      <form onSubmit={submit}>
        <div className="admin-login-brand"><span><Bike size={25} /></span><div><b>ZUGU</b><small>Operations Centre</small></div></div>
        <h1>Administrator sign in</h1>
        <label>Username<input value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" required /></label>
        <label>Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" required /></label>
        {error && <p className="admin-error">{error}</p>}
        <button type="submit">Sign in</button>
      </form>
    </main>
  );
}
