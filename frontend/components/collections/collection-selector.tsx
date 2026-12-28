"use client";

import { useState, useEffect, useRef } from "react";
import { Check, ChevronDown, Plus } from "lucide-react";
import { cn, API_BASE, type CollectionItem } from "@/lib/utils";

interface Props {
  value: string;
  onChange: (id: string) => void;
}

export function CollectionSelector({ value, onChange }: Props) {
  const [collections, setCollections] = useState<CollectionItem[]>([]);
  const [open, setOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [newName, setNewName] = useState("");
  const [error, setError] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  // reload on open, so the document counts are current
  useEffect(() => {
    fetch(`${API_BASE}/collections`)
      .then((r) => (r.ok ? r.json() : []))
      .then(setCollections)
      .catch(() => {});
  }, [open]);

  useEffect(() => {
    function close(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  async function handleCreate() {
    if (!newName.trim()) return;
    setError(false);
    const resp = await fetch(`${API_BASE}/collections`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: newName.trim() }),
    }).catch(() => null);
    if (!resp?.ok) {
      setError(true);
      return;
    }
    const coll = await resp.json();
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
          <span className="block text-xs text-rail-muted">Collection</span>
          <span className="block truncate text-sm font-medium">{current?.name || "Default"}</span>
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
                <span className="min-w-0 flex-1 truncate font-medium">{c.name}</span>
                <span className="text-xs text-muted-foreground">{c.document_count}</span>
                <Check size={14} className={cn("text-primary", c.id !== value && "invisible")} />
              </button>
            ))}
          </div>
          <div className="border-t border-border p-1">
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
            {error && <p role="alert" className="px-2 pb-1 text-xs text-danger">The collection was not created. Try again.</p>}
          </div>
        </div>
      )}
    </div>
  );
}
