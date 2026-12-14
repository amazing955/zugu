import { useState } from "react";
import type { FormEvent } from "react";
import { Button } from "../../../components/buttons/Button";
import { StatusBar } from "../../../components/common/Brand";
import { TopBar } from "../../../components/common/TopBar";
import { Field } from "../../../components/inputs/Field";
import type { AuthUser } from "../../../types/auth";
import type { Role } from "../../../types/navigation";

export function Login({
  role,
  go,
  onLogin,
  onAuthenticated,
}: {
  role: Role;
  go: (screen: string) => void;
  onLogin: (username: string, password: string) => Promise<AuthUser>;
  onAuthenticated: (user: AuthUser) => void;
}) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      onAuthenticated(await onLogin(username.trim(), password));
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Unable to log in. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="screen scroll-screen">
      <StatusBar />
      <TopBar
        title="Log in to ZUGU"
        onBack={() => go(role === "rider" ? "rider-welcome" : "welcome")}
      />
      <main className="page">
        <span className="eyebrow">{role === "rider" ? "RIDER ACCOUNT" : "PASSENGER ACCOUNT"}</span>
        <h1>Welcome back</h1>
        <p className="muted">Use your ZUGU username and password to continue.</p>
        <form className="form-stack" onSubmit={submit}>
          <Field
            label="Username"
            placeholder="Your username"
            autoComplete="username"
            value={username}
            onChange={setUsername}
            required
          />
          <Field
            label="Password"
            placeholder="Your password"
            icon="lock"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={setPassword}
            required
          />
          {error && (
            <p className="form-message form-error" role="alert">
              {error}
            </p>
          )}
          <Button type="submit" disabled={submitting}>
            {submitting ? "Logging in..." : "Log in"}
          </Button>
        </form>
        <p className="auth-switch">
          New to ZUGU?{" "}
          <button
            type="button"
            onClick={() => go(role === "rider" ? "rider-register" : "register")}
          >
            Create an account
          </button>
        </p>
      </main>
    </div>
  );
}
