"use client";

import { useEffect, useState } from "react";
import { Modal } from "@/components/modal";
import { api, type CollectionItem, type User } from "@/lib/utils";

interface Access {
  is_team: boolean;
  user_ids: string[];
}

interface Props {
  collection: CollectionItem;
  me: User;
  onClose: () => void;
  onDeleted: () => void;
}

export function ShareCollection({ collection, me, onClose, onDeleted }: Props) {
  const [people, setPeople] = useState<User[]>([]);
  const [access, setAccess] = useState<Access | null>(null);
  const [error, setError] = useState("");
  const [confirming, setConfirming] = useState(false);
  const url = `/collections/${collection.id}`;

  useEffect(() => {
    Promise.all([api<User[]>("/users"), api<Access>(`${url}/access`)])
      .then(([users, current]) => { setPeople(users); setAccess(current); })
      .catch((e: Error) => setError(e.message));
  }, [url]);

  async function run(action: () => Promise<unknown>, done: () => void) {
    setError("");
    try {
      await action();
      done();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const others = people.filter((p) => p.is_active && p.id !== me.id);

  return (
    <Modal title={`Who can open ${collection.name}`} onClose={onClose}>
      <div className="space-y-4 p-5">
        {error && <p role="alert" className="text-sm text-danger">{error}</p>}
        {access && (
          <>
            <label className="flex items-start gap-3">
              <input
                type="checkbox"
                checked={access.is_team}
                onChange={(e) => setAccess({ ...access, is_team: e.target.checked })}
                className="mt-1 size-4 accent-primary"
              />
              <span>
                <span className="block font-medium">Everyone in the team</span>
                <span className="block text-sm text-muted-foreground">Includes people who join later.</span>
              </span>
            </label>
            {!access.is_team && (
              <fieldset>
                <legend className="mb-1 text-sm font-medium">Or only these people</legend>
                {others.length === 0 && <p className="text-sm text-muted-foreground">Nobody else has an account yet.</p>}
                <div className="max-h-56 overflow-y-auto">
                  {others.map((p) => (
                    <label key={p.id} className="flex items-center gap-3 rounded-md px-1 py-1.5 hover:bg-muted">
                      <input
                        type="checkbox"
                        checked={access.user_ids.includes(p.id)}
                        onChange={(e) => setAccess({
                          ...access,
                          user_ids: e.target.checked
                            ? [...access.user_ids, p.id]
                            : access.user_ids.filter((id) => id !== p.id),
                        })}
                        className="size-4 accent-primary"
                      />
                      <span className="min-w-0 flex-1 truncate text-sm">{p.name}</span>
                      <span className="truncate text-xs text-muted-foreground">{p.email}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
            )}
            <p className="text-sm text-muted-foreground">They can read and add documents. Your questions stay private.</p>
            <button
              onClick={() => run(() => api(`${url}/access`, { method: "PUT", json: access }), onClose)}
              className="w-full rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground hover:opacity-90"
            >
              Save access
            </button>
          </>
        )}
        <div className="border-t border-border pt-4">
          {confirming ? (
            <>
              <p className="mb-3 text-sm">
                This deletes the collection, its {collection.document_count} documents and every question asked in it, for everyone. It cannot be undone.
              </p>
              <div className="flex gap-2">
                <button onClick={() => run(() => api(url, { method: "DELETE" }), onDeleted)} className="rounded-lg bg-[#a63a2b] px-4 py-2 text-sm font-semibold text-white hover:opacity-90">
                  Delete collection
                </button>
                <button onClick={() => setConfirming(false)} className="rounded-lg px-4 py-2 text-sm hover:bg-muted">Keep it</button>
              </div>
            </>
          ) : (
            <button onClick={() => setConfirming(true)} className="text-sm text-danger hover:underline">Delete collection</button>
          )}
        </div>
      </div>
    </Modal>
  );
}
