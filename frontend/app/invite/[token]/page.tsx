"use client";

import { use, useEffect, useState, type FormEvent } from "react";
import { AuthCard, FIELD, SUBMIT } from "@/components/auth-card";
import { api } from "@/lib/utils";

export default function Invite({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const [invite, setInvite] = useState<{ email: string; name: string } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<{ email: string; name: string }>(`/auth/invites/${token}`).then(setInvite).catch((e: Error) => setError(e.message));
  }, [token]);

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api(`/auth/invites/${token}`, { json: Object.fromEntries(new FormData(e.currentTarget)) });
      location.assign("/");
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <AuthCard title={invite?.name ? "Choose a new password" : "Create your account"}>
      {invite && (
        <form onSubmit={handleSubmit} className="space-y-5">
          <label className="block text-sm font-medium">
            Email
            <input
              name="email" type="email" autoComplete="username" required
              defaultValue={invite.email} readOnly={Boolean(invite.email)}
              className={`${FIELD} read-only:bg-muted`}
            />
          </label>
          <label className="block text-sm font-medium">
            Your name
            <input
              name="name" autoComplete="name" required maxLength={255} dir="auto"
              defaultValue={invite.name} readOnly={Boolean(invite.name)}
              className={`${FIELD} read-only:bg-muted`}
            />
          </label>
          <label className="block text-sm font-medium">
            Password
            <input name="password" type="password" autoComplete="new-password" required minLength={10} className={FIELD} />
            <span className="mt-1 block font-normal text-muted-foreground">At least 10 characters.</span>
          </label>
          <button disabled={busy} className={SUBMIT}>{invite.name ? "Save password" : "Create account"}</button>
        </form>
      )}
      {error && <p role="alert" className="mt-4 text-sm text-danger">{error}</p>}
      {error && !invite && <a href="/login" className="mt-4 text-sm text-primary underline">Go to the login page</a>}
    </AuthCard>
  );
}
