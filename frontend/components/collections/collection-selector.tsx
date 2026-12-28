"use client";

import { useState, useEffect, useRef } from "react";
import { Check, ChevronDown, Lock, Plus, Settings2, Users } from "lucide-react";
import { api, cn, type CollectionItem, type User } from "@/lib/utils";
import { ShareCollection } from "./share-collection";

interface Props {
  me: User;
  value: string;
  onChange: (id: string) => void;
}

export function CollectionSelector({ me, value, onChange }: Props) {
  const [collections, setCollections] = useState<CollectionItem[]>([]);
  const [open, setOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [newName, setNewName] = useState("");
  const [error, setError] = useState("");
  const [managing, setManaging] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  // reload on open, so the document counts are current
  useEffect(() => {
    api<CollectionItem[]>("/collections").then(setCollections).catch(() => {});
  }, [open, managing]);

  useEffect(() => {
    function close(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  async function handleCreate() {
    if (!newName.trim()) return;
    setError("");
    let coll: CollectionItem;
    try {
      coll = await api<CollectionItem>("/collections", { json: { name: newName.trim() } });
    } catch (e) {
      setError((e as Error).message);
      return;
    }
    setCollections((prev) => [...prev, coll]);
    onChange(coll.id);
    setNewName("");
    setCreating(false);
    setOpen(false);
  }

  const current = collections.find((c) => c.id === value);

  return (
    <div ref={ref} className="relative" onKeyDown={(e) => { if (e.key === "Escape") setOpen(false); }}>
      <button
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="flex w-full items-center justify-between gap-2 rounded-lg bg-rail-raised px-3 py-2.5 text-left transition-colors hover:bg-rail-line"
      >
        <span className="min-w-0">
          <span className="flex items-center gap-1.5 text-xs text-rail-muted">
            {current && <AccessIcon collection={current} />}
            {!current ? "Collection" : current.is_team ? "Whole team" : current.is_shared ? "Shared" : "Private"}
          </span>
          <span dir="auto" className="block truncate text-sm font-medium">{current?.name ?? "Loading"}</span>
        </span>
        <ChevronDown size={16} className={cn("shrink-0 transition-transform", open && "rotate-180")} />
      </button>
      {open && (
        <div className="absolute inset-x-0 top-full z-50 mt-1 rounded-lg border border-border bg-card text-foreground shadow-xl">
          <div className="max-h-60 overflow-y-auto p-1">
            {collections.map((c) => (
              <button
                key={c.id}
                onClick={() => { onChange(c.id); setOpen(false); }}
                className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-left text-sm transition-colors hover:bg-muted"
              >
                <span className="text-muted-foreground"><AccessIcon collection={c} /></span>
                <span dir="auto" className="min-w-0 flex-1 truncate font-medium">{c.name}</span>
                <span className="text-xs text-muted-foreground">{c.document_count}</span>
                <Check size={14} className={cn("text-primary", c.id !== value && "invisible")} />
              </button>
            ))}
          </div>
          <div className="border-t border-border p-1">
            {current?.can_manage && current.id !== "default" && (
              <button
                onClick={() => { setManaging(true); setOpen(false); }}
                className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-left text-sm transition-colors hover:bg-muted"
              >
                <Settings2 size={14} className="shrink-0" /> <span className="truncate">Share or delete {current.name}</span>
              </button>
            )}
            {creating ? (
              <div className="flex gap-1 p-1">
                <input
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  onKeyDown={(e) => { if (e.key === "Enter") handleCreate(); }}
                  aria-label="Collection name"
                  placeholder="Collection name"
                  dir="auto"
                  className="min-w-0 flex-1 rounded-md bg-muted px-2 py-1.5 text-sm"
                  autoFocus
                />
                <button onClick={handleCreate} className="rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground">
                  Create
                </button>
              </div>
            ) : (
              <button
                onClick={() => setCreating(true)}
                className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm transition-colors hover:bg-muted"
              >
                <Plus size={14} /> New collection
              </button>
            )}
            {error && <p role="alert" className="px-2 pb-1 text-xs text-danger">{error}</p>}
          </div>
        </div>
      )}
      {managing && current && (
        <ShareCollection
          collection={current}
          me={me}
          onClose={() => setManaging(false)}
          onDeleted={() => { setManaging(false); onChange("default"); }}
        />
      )}
    </div>
  );
}

function AccessIcon({ collection }: { collection: CollectionItem }) {
  return collection.is_team || collection.is_shared ? <Users size={12} /> : <Lock size={12} />;
}
