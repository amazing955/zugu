import { useState } from "react";
import type { FormEvent } from "react";
import { StatusBar } from "../../../components/common/Brand";
import { TopBar } from "../../../components/common/TopBar";
import { Button } from "../../../components/buttons/Button";
import { Field } from "../../../components/inputs/Field";
import type { AuthUser } from "../../../types/auth";

export function Verify({
  go,
  phoneNumber,
  onVerify,
  onResend,
  onAuthenticated,
}: {
  go: (screen: string) => void;
  phoneNumber: string | null;
  onVerify: (code: string) => Promise<AuthUser>;
  onResend: () => Promise<void>;
  onAuthenticated: (user: AuthUser) => void;
}) {
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const user = await onVerify(code);
      onAuthenticated(user);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Code verification failed.");
    } finally {
      setSubmitting(false);
    }
  }

  async function resend() {
    setError(null);
    setMessage(null);
    try {
      await onResend();
      setMessage("A new code has been sent.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not resend the code.");
    }
  }

  if (!phoneNumber) {
    return (
      <div className="screen">
        <StatusBar />
        <TopBar title="Verify your number" onBack={() => go("register")} />
        <main className="page verify-page">
          <h1>Start registration first</h1>
          <p className="muted">Enter your details and phone number to request a verification code.</p>
          <Button onClick={() => go("register")}>Back to registration</Button>
        </main>
      </div>
    );
  }

  return (
    <div className="screen">
      <StatusBar />
      <TopBar title="Verify your number" onBack={() => go("register")} />
      <main className="page verify-page">
        <h1>Enter your verification code</h1>
        <p className="muted">We sent a 6-digit code to {phoneNumber}. It expires in 5 minutes.</p>
        <form className="form-stack" onSubmit={submit}>
          <Field
            label="Verification code"
            placeholder="6-digit code"
            type="text"
            autoComplete="one-time-code"
            value={code}
            onChange={setCode}
            required
          />
          {error && <p className="form-message form-error" role="alert">{error}</p>}
          {message && <p className="form-message" role="status">{message}</p>}
          <Button type="submit" disabled={submitting || code.length !== 6}>
            {submitting ? "Verifying..." : "Verify phone"}
          </Button>
          <Button onClick={() => void resend()} kind="secondary">
            Resend code
          </Button>
        </form>
      </main>
    </div>
  );
}
