"use client";

import { useState, type FormEvent } from "react";
import { AuthCard, FIELD, SUBMIT } from "@/components/auth-card";
import { api } from "@/lib/utils";

export default function Login() {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/auth/login", { json: Object.fromEntries(new FormData(e.currentTarget)) });
      const next = new URLSearchParams(location.search).get("next") ?? "/";
      // only paths of this site, so a crafted link cannot send people elsewhere
      location.assign(/^\/(?![/\\])/.test(next) ? next : "/");
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <AuthCard title="Log in">
      <form onSubmit={handleSubmit} className="space-y-5">
        <label className="block text-sm font-medium">
          Email
          <input name="email" type="email" autoComplete="username" required autoFocus className={FIELD} />
        </label>
        <label className="block text-sm font-medium">
          Password
          <input name="password" type="password" autoComplete="current-password" required className={FIELD} />
        </label>
        {error && <p role="alert" className="text-sm text-danger">{error}</p>}
        <button disabled={busy} className={SUBMIT}>Log in</button>
      </form>
      <p className="mt-6 text-sm text-muted-foreground">
        No account or forgot your password? Ask an admin of your team.
      </p>
    </AuthCard>
  );
}
