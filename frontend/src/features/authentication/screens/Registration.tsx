import { useState } from "react";
import type { FormEvent } from "react";
import type { RegistrationPayload } from "../../../types/auth";
import type { Role } from "../../../types/navigation";
import { StatusBar } from "../../../components/common/Brand";
import { TopBar } from "../../../components/common/TopBar";
import { Button } from "../../../components/buttons/Button";
import { Field } from "../../../components/inputs/Field";

export function Registration({
  role,
  go,
  onRegister,
}: {
  role: Role;
  go: (screen: string) => void;
  onRegister: (payload: RegistrationPayload) => Promise<void>;
}) {
  const rider = role === "rider";
  const [values, setValues] = useState({
    username: "",
    phone_number: "",
    email: "",
    password: "",
    password2: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function update(field: keyof typeof values, value: string) {
    setValues((current) => ({ ...current, [field]: value }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await onRegister({
        ...values,
        role: rider ? "RIDER" : "PASSENGER",
      });
      go("verify");
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Unable to create your account. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="screen scroll-screen">
      <StatusBar />
      <TopBar
        title={rider ? "Rider registration" : "Create your account"}
        onBack={() => go(rider ? "rider-welcome" : "welcome")}
      />
      <main className="page">
        <div className="progress">
          <i style={{ width: "72%" }} />
        </div>
        <span className="step-label">{rider ? "RIDER ACCOUNT" : "STEP 1 OF 2"}</span>
        <h1>{rider ? "Create your rider account" : "Let’s get you moving"}</h1>
        <p className="muted">
          {rider
            ? "Create your login. Rider and motorcycle verification is not available in the current backend."
            : "Create an account with your Ugandan mobile number."}
        </p>
        <form className="form-stack" onSubmit={submit}>
          <Field
            label="Username"
            placeholder="Choose a username"
            autoComplete="username"
            value={values.username}
            onChange={(value) => update("username", value)}
            required
          />
          <Field
            label="Phone number"
            placeholder="+256 7XX XXX XXX"
            type="tel"
            autoComplete="tel"
            value={values.phone_number}
            onChange={(value) => update("phone_number", value)}
          />
          <Field
            label="Email (optional)"
            placeholder="name@example.com"
            type="email"
            autoComplete="email"
            value={values.email}
            onChange={(value) => update("email", value)}
          />
          <Field
            label="Password"
            placeholder="Minimum 8 characters"
            icon="lock"
            type="password"
            autoComplete="new-password"
            value={values.password}
            onChange={(value) => update("password", value)}
            required
          />
          <Field
            label="Confirm password"
            placeholder="Repeat your password"
            icon="lock"
            type="password"
            autoComplete="new-password"
            value={values.password2}
            onChange={(value) => update("password2", value)}
            required
          />
          {!rider && (
            <label className="check-row">
              <input type="checkbox" defaultChecked />
              <span>
                I agree to the <b>Terms of Service</b> and <b>Privacy Policy</b>.
              </span>
            </label>
          )}
          {error && (
            <p className="form-message form-error" role="alert">
              {error}
            </p>
          )}
          <Button type="submit" disabled={submitting}>
            {submitting ? "Sending code..." : "Send verification code"}
          </Button>
        </form>
      </main>
    </div>
  );
}
