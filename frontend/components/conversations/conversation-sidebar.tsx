"use client";

import { useState, useEffect } from "react";
import { Trash2 } from "lucide-react";
import { cn, API_BASE, type ConversationSummary } from "@/lib/utils";

interface Props {
  collectionId: string;
  activeId?: string;
  /** Changes when a conversation was saved, so the list reloads. */
  version: number;
  onSelect: (id: string) => void;
  onNew: () => void;
}

export function ConversationSidebar({ collectionId, activeId, version, onSelect, onNew }: Props) {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);

  useEffect(() => {
    let live = true;
    fetch(`${API_BASE}/conversations?collection_id=${collectionId}`)
      .then((r) => (r.ok ? r.json() : []))
      .then((list) => { if (live) setConversations(list); })
      .catch(() => {});
    return () => { live = false; };
  }, [collectionId, version]);

  async function handleDelete(id: string) {
    const resp = await fetch(`${API_BASE}/conversations/${id}`, { method: "DELETE" }).catch(() => null);
    if (!resp?.ok) return;
    setConversations((prev) => prev.filter((c) => c.id !== id));
    if (activeId === id) onNew();
  }

  return (
    <section>
      <h2 className="px-2 pb-1 text-sm font-semibold">Past questions</h2>
      {conversations.length === 0 && (
        <p className="px-2 py-1 text-sm text-rail-muted">Your questions are saved here.</p>
      )}
      <ul>
        {conversations.map((c) => (
          <li
            key={c.id}
            className={cn(
              "group flex items-center rounded-md transition-colors",
              c.id === activeId ? "bg-rail-raised" : "hover:bg-rail-raised",
            )}
          >
            <button onClick={() => onSelect(c.id)} dir="auto" className="min-w-0 flex-1 truncate px-2 py-2 text-start text-sm">
              {c.title}
            </button>
            <button
              onClick={() => handleDelete(c.id)}
              className="p-2 text-rail-muted opacity-0 transition-opacity hover:text-white focus-visible:opacity-100 group-hover:opacity-100 [@media(hover:none)]:opacity-100"
              aria-label={`Delete conversation: ${c.title}`}
            >
              <Trash2 size={14} />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
