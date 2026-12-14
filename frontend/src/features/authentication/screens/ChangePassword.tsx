import { useState } from "react";
import type { FormEvent } from "react";
import { Button } from "../../../components/buttons/Button";
import { StatusBar } from "../../../components/common/Brand";
import { TopBar } from "../../../components/common/TopBar";
import { Field } from "../../../components/inputs/Field";
import type { PasswordChangePayload } from "../../../types/auth";

const EMPTY_PASSWORDS: PasswordChangePayload = {
  current_password: "",
  new_password: "",
  confirm_password: "",
};

export function ChangePassword({
  go,
  onChangePassword,
}: {
  go: (screen: string) => void;
  onChangePassword: (payload: PasswordChangePayload) => Promise<void>;
}) {
  const [passwords, setPasswords] = useState(EMPTY_PASSWORDS);
  const [error, setError] = useState<string | null>(null);
  const [changed, setChanged] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  function update(field: keyof PasswordChangePayload, value: string) {
    setPasswords((current) => ({ ...current, [field]: value }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await onChangePassword(passwords);
      setChanged(true);
      setPasswords(EMPTY_PASSWORDS);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Unable to change your password. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="screen scroll-screen">
      <StatusBar />
      <TopBar title="Change password" onBack={() => go("profile")} />
      <main className="page">
        <h1>Keep your account secure</h1>
        <p className="muted">Enter your current password and choose a new one.</p>
        <form className="form-stack" onSubmit={submit}>
          <Field
            label="Current password"
            placeholder="Current password"
            type="password"
            autoComplete="current-password"
            value={passwords.current_password}
            onChange={(value) => update("current_password", value)}
            required
          />
          <Field
            label="New password"
            placeholder="At least 8 characters"
            type="password"
            autoComplete="new-password"
            value={passwords.new_password}
            onChange={(value) => update("new_password", value)}
            required
          />
          <Field
            label="Confirm new password"
            placeholder="Enter your new password again"
            type="password"
            autoComplete="new-password"
            value={passwords.confirm_password}
            onChange={(value) => update("confirm_password", value)}
            required
          />
          {error && (
            <p className="form-message form-error" role="alert">
              {error}
            </p>
          )}
          {changed ? (
            <>
              <p className="form-message form-success" role="status">
                Password changed. Log in again to continue.
              </p>
              <Button onClick={() => go("login")}>Continue to log in</Button>
            </>
          ) : (
            <Button type="submit" disabled={submitting}>
              {submitting ? "Updating..." : "Update password"}
            </Button>
          )}
        </form>
      </main>
    </div>
  );
}
