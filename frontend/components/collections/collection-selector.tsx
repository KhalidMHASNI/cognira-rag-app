"use client";

import { useState, useEffect, useRef } from "react";
import { ChevronDown, Plus } from "lucide-react";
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
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetch(`${API_BASE}/collections/`)
      .then((r) => (r.ok ? r.json() : []))
      .then(setCollections)
      .catch(() => {});
  }, []);

  useEffect(() => {
    function close(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  async function handleCreate() {
    if (!newName.trim()) return;
    const resp = await fetch(`${API_BASE}/collections/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: newName.trim() }),
    });
    if (resp.ok) {
      const coll = await resp.json();
      setCollections((prev) => [...prev, coll]);
      onChange(coll.id);
      setNewName("");
      setCreating(false);
      setOpen(false);
    }
  }

  const current = collections.find((c) => c.id === value);

  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-1.5 rounded-md border border-border px-3 py-1.5 text-xs hover:bg-muted transition-colors"
      >
        <span className="truncate max-w-[120px]">{current?.name || "default"}</span>
        <ChevronDown size={12} />
      </button>
      {open && (
        <div className="absolute right-0 top-full mt-1 w-56 rounded-lg border border-border bg-card shadow-lg z-50">
          <div className="p-1 max-h-48 overflow-y-auto">
            {collections.map((c) => (
              <button
                key={c.id}
                onClick={() => { onChange(c.id); setOpen(false); }}
                className={cn(
                  "w-full text-left px-3 py-2 rounded-md text-xs transition-colors",
                  c.id === value ? "bg-primary/10 text-primary" : "hover:bg-muted",
                )}
              >
                <span className="font-medium">{c.name}</span>
                <span className="ml-2 text-muted-foreground">{c.document_count} docs</span>
              </button>
            ))}
          </div>
          <div className="border-t border-border p-2">
            {creating ? (
              <div className="flex gap-1">
                <input
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleCreate()}
                  placeholder="Collection name"
                  className="flex-1 rounded-md bg-muted px-2 py-1 text-xs outline-none"
                  autoFocus
                />
                <button onClick={handleCreate} className="text-xs text-primary px-2">Add</button>
              </div>
            ) : (
              <button
                onClick={() => setCreating(true)}
                className="flex items-center gap-1.5 w-full px-3 py-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors"
              >
                <Plus size={12} /> New collection
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
