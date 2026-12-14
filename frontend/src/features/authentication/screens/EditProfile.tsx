import { useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { Button } from "../../../components/buttons/Button";
import { StatusBar } from "../../../components/common/Brand";
import { TopBar } from "../../../components/common/TopBar";
import { Field } from "../../../components/inputs/Field";
import type { AuthUser, ProfileUpdatePayload } from "../../../types/auth";

export function EditProfile({
  user,
  go,
  onSave,
}: {
  user: AuthUser | null;
  go: (screen: string) => void;
  onSave: (payload: ProfileUpdatePayload) => Promise<AuthUser>;
}) {
  const [email, setEmail] = useState(user?.email ?? "");
  const [phoneNumber, setPhoneNumber] = useState(user?.phone_number ?? "");
  const [photo, setPhoto] = useState<File | undefined>();
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  function choosePhoto(event: ChangeEvent<HTMLInputElement>) {
    setPhoto(event.target.files?.[0]);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await onSave({
        email: email.trim(),
        phone_number: phoneNumber.trim(),
        ...(photo ? { profile_photo: photo } : {}),
      });
      setSaved(true);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Unable to update your profile. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="screen scroll-screen">
      <StatusBar />
      <TopBar title="Personal information" onBack={() => go("profile")} />
      <main className="page">
        {!user ? (
          <>
            <h1>Log in to edit your profile</h1>
            <p className="muted">Profile updates require an authenticated account.</p>
            <Button onClick={() => go("login")}>Go to log in</Button>
          </>
        ) : (
          <>
            <h1>Update your details</h1>
            <p className="muted">Your username cannot be changed here.</p>
            <form className="form-stack" onSubmit={submit}>
              <Field label="Username" value={user.username} placeholder="" readOnly />
              <Field
                label="Email"
                placeholder="name@example.com"
                type="email"
                autoComplete="email"
                value={email}
                onChange={setEmail}
              />
              <Field
                label="Phone number"
                placeholder="+256 7XX XXX XXX"
                type="tel"
                autoComplete="tel"
                value={phoneNumber}
                onChange={setPhoneNumber}
              />
              <label className="field-wrap">
                <span className="field-label">Profile photo</span>
                <input type="file" accept="image/*" onChange={choosePhoto} />
              </label>
              {error && (
                <p className="form-message form-error" role="alert">
                  {error}
                </p>
              )}
              {saved && (
                <p className="form-message form-success" role="status">
                  Your profile was updated.
                </p>
              )}
              <Button type="submit" disabled={submitting}>
                {submitting ? "Saving..." : "Save changes"}
              </Button>
            </form>
          </>
        )}
      </main>
    </div>
  );
}
