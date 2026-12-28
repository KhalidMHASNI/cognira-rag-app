"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { FIELD } from "@/components/auth-card";
import { ThemeToggle } from "@/components/theme-toggle";
import { api, type User } from "@/lib/utils";

interface Invite {
  id: string;
  email: string;
  is_admin: boolean;
}

interface Key {
  id: string;
  name: string;
}

interface Check {
  name: string;
  ok: boolean;
  detail: string;
}

const BUTTON = "rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition-opacity hover:opacity-90 disabled:opacity-50";
const TEXT_BUTTON = "rounded-md px-2 py-1 text-sm text-primary hover:bg-muted disabled:opacity-50";

export default function Settings() {
  const [me, setMe] = useState<User | null>(null);

  useEffect(() => {
    api<User>("/auth/me").then(setMe).catch(() => {});
  }, []);

  async function logout() {
    await api("/auth/logout", { method: "POST" }).catch(() => {});
    location.assign("/login");
  }

  if (!me) return null;

  return (
    <main className="mx-auto max-w-3xl px-5 py-6 sm:px-8">
      <header className="flex items-center gap-3">
        <Link href="/" className="flex items-center gap-2 rounded-md px-2 py-2 text-sm hover:bg-muted">
          <ArrowLeft size={16} /> Back to Cognira
        </Link>
        <div className="ml-auto"><ThemeToggle /></div>
      </header>
      <h1 className="mb-8 mt-6 font-display text-4xl">Settings</h1>
      {me.is_admin && <Status />}
      {me.is_admin && <People me={me} />}
      <Password />
      <Keys />
      <Section title="Your account">
        <p className="mb-4 text-sm text-muted-foreground">Logged in as {me.name}, {me.email}</p>
        <button onClick={logout} className={BUTTON}>Log out</button>
      </Section>
    </main>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="border-t border-border py-8">
      <h2 className="mb-4 text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function OneTimeSecret({ label, value }: { label: string; value: string }) {
  return (
    <label className="mt-4 block rounded-lg border border-[#e3a008] p-4 text-sm font-medium">
      {label}
      <input readOnly value={value} onFocus={(e) => e.target.select()} className={`${FIELD} font-mono text-sm`} />
    </label>
  );
}

function Status() {
  const [checks, setChecks] = useState<Check[] | null>(null);
  const [state, setState] = useState<"idle" | "busy" | string>("idle");

  async function run() {
    setState("busy");
    try {
      setChecks(await api<Check[]>("/status"));
      setState("idle");
    } catch (e) {
      setState((e as Error).message);
    }
  }

  return (
    <Section title="System check">
      <p className="mb-4 text-sm text-muted-foreground">Sends a short test to the AI models and the services behind the app.</p>
      <button onClick={run} disabled={state === "busy"} className={BUTTON}>{state === "busy" ? "Checking" : "Run the check"}</button>
      {state !== "idle" && state !== "busy" && <p role="alert" className="mt-3 text-sm text-danger">{state}</p>}
      {checks && (
        <ul className="mt-5 divide-y divide-border">
          {checks.map((c) => (
            <li key={c.name} className="py-3 text-sm sm:flex sm:gap-4">
              <span className="block w-48 shrink-0 font-medium">{c.name}</span>
              <span className={`block w-24 shrink-0 font-semibold ${c.ok ? "text-primary" : "text-danger"}`}>{c.ok ? "Working" : "Problem"}</span>
              <span className="block min-w-0 break-words text-muted-foreground">{c.detail}</span>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

function People({ me }: { me: User }) {
  const [users, setUsers] = useState<User[]>([]);
  const [invites, setInvites] = useState<Invite[]>([]);
  const [link, setLink] = useState<{ label: string; value: string } | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setUsers(await api<User[]>("/users"));
    setInvites(await api<Invite[]>("/invites"));
  }, []);

  const run = useCallback(async (action: () => Promise<unknown>) => {
    setError("");
    try {
      await action();
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }, [load]);

  useEffect(() => { run(async () => {}); }, [run]);

  function invite(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    run(async () => {
      const created = await api<{ email: string; link: string; days: number }>("/invites", {
        json: { email: data.get("email"), is_admin: data.get("is_admin") === "on" },
      });
      setLink({ label: `Send this link to ${created.email}. It works once, for ${created.days} days, and is shown only now.`, value: created.link });
      form.reset();
    });
  }

  function reset(user: User) {
    run(async () => {
      const created = await api<{ link: string; days: number }>(`/users/${user.id}/reset-link`, { method: "POST" });
      setLink({ label: `Send this link to ${user.name} to choose a new password. It works once, for ${created.days} days.`, value: created.link });
    });
  }

  const update = (user: User, change: Partial<User>) => run(() => api(`/users/${user.id}`, { method: "PATCH", json: change }));

  return (
    <Section title="People">
      <form onSubmit={invite} className="flex flex-wrap items-end gap-3">
        <label className="min-w-60 flex-1 text-sm font-medium">
          Invite by email
          <input name="email" type="email" required className={FIELD} />
        </label>
        <label className="flex items-center gap-2 py-3 text-sm">
          <input name="is_admin" type="checkbox" className="size-4 accent-primary" /> Admin
        </label>
        <button className={BUTTON}>Create invitation</button>
      </form>
      {link && <OneTimeSecret {...link} />}
      {error && <p role="alert" className="mt-3 text-sm text-danger">{error}</p>}
      <ul className="mt-6 divide-y divide-border">
        {users.map((u) => (
          <li key={u.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-3">
            <span className="min-w-48 flex-1">
              <span className="block text-sm font-medium">{u.name}{u.is_admin && ", admin"}{!u.is_active && ", deactivated"}</span>
              <span className="block text-sm text-muted-foreground">{u.email}</span>
            </span>
            {u.id !== me.id && (
              <span className="flex flex-wrap">
                {u.is_active && <button className={TEXT_BUTTON} onClick={() => reset(u)}>Reset password</button>}
                {u.is_active && (
                  <button className={TEXT_BUTTON} onClick={() => update(u, { is_admin: !u.is_admin })}>
                    {u.is_admin ? "Remove admin" : "Make admin"}
                  </button>
                )}
                <button className={TEXT_BUTTON} onClick={() => update(u, { is_active: !u.is_active })}>
                  {u.is_active ? "Deactivate" : "Activate"}
                </button>
              </span>
            )}
          </li>
        ))}
        {invites.filter((i) => !users.some((u) => u.email === i.email)).map((i) => (
          <li key={i.id} className="flex items-center gap-3 py-3">
            <span className="flex-1 text-sm text-muted-foreground">{i.email}, invited{i.is_admin && " as admin"}</span>
            <button className={TEXT_BUTTON} onClick={() => run(() => api(`/invites/${i.id}`, { method: "DELETE" }))}>Cancel invitation</button>
          </li>
        ))}
      </ul>
    </Section>
  );
}

function Password() {
  const [note, setNote] = useState("");

  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    try {
      await api("/auth/password", { json: Object.fromEntries(new FormData(form)) });
      setNote("Password changed. Other devices were logged out.");
      form.reset();
    } catch (err) {
      setNote((err as Error).message);
    }
  }

  return (
    <Section title="Password">
      <form onSubmit={save} className="max-w-sm space-y-4">
        <label className="block text-sm font-medium">
          Current password
          <input name="current" type="password" autoComplete="current-password" required className={FIELD} />
        </label>
        <label className="block text-sm font-medium">
          New password
          <input name="new" type="password" autoComplete="new-password" required minLength={10} className={FIELD} />
          <span className="mt-1 block font-normal text-muted-foreground">At least 10 characters.</span>
        </label>
        <button className={BUTTON}>Change password</button>
        {note && <p role="status" className="text-sm">{note}</p>}
      </form>
    </Section>
  );
}

function Keys() {
  const [keys, setKeys] = useState<Key[]>([]);
  const [secret, setSecret] = useState("");
  const [error, setError] = useState("");

  const run = useCallback(async (action: () => Promise<unknown>) => {
    setError("");
    try {
      await action();
      setKeys(await api<Key[]>("/keys"));
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useEffect(() => { run(async () => {}); }, [run]);

  function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    run(async () => {
      const created = await api<{ key: string }>("/keys", { json: { name: new FormData(form).get("name") } });
      setSecret(created.key);
      form.reset();
    });
  }

  return (
    <Section title="API keys">
      <p className="mb-4 text-sm text-muted-foreground">For scripts and other programs. A key can do everything you can do.</p>
      <form onSubmit={create} className="flex flex-wrap items-end gap-3">
        <label className="min-w-60 flex-1 text-sm font-medium">
          What is it for?
          <input name="name" required maxLength={255} className={FIELD} />
        </label>
        <button className={BUTTON}>Create key</button>
      </form>
      {secret && <OneTimeSecret label="Copy the key now. It is not shown again." value={secret} />}
      {error && <p role="alert" className="mt-3 text-sm text-danger">{error}</p>}
      <ul className="mt-4 divide-y divide-border">
        {keys.map((k) => (
          <li key={k.id} className="flex items-center gap-3 py-3 text-sm">
            <span className="flex-1">{k.name}</span>
            <button className={TEXT_BUTTON} onClick={() => run(() => api(`/keys/${k.id}`, { method: "DELETE" }))}>Delete</button>
          </li>
        ))}
      </ul>
    </Section>
  );
}
