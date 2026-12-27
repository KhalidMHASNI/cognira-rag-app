"use client";

import { useState, useEffect } from "react";
import { MessageSquarePlus, Trash2 } from "lucide-react";
import { cn, API_BASE, type ConversationSummary } from "@/lib/utils";

interface Props {
  collectionId: string;
  activeId?: string;
  onSelect: (id: string) => void;
  onNew: () => void;
}

export function ConversationSidebar({ collectionId, activeId, onSelect, onNew }: Props) {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);

  useEffect(() => {
    fetch(`${API_BASE}/conversations/?collection_id=${collectionId}`)
      .then((r) => (r.ok ? r.json() : []))
      .then(setConversations)
      .catch(() => {});
  }, [collectionId]);

  async function handleDelete(e: React.MouseEvent, id: string) {
    e.stopPropagation();
    await fetch(`${API_BASE}/conversations/${id}`, { method: "DELETE" });
    setConversations((prev) => prev.filter((c) => c.id !== id));
    if (activeId === id) onNew();
  }

  return (
    <div className="w-56 border-r border-border bg-card flex flex-col h-full shrink-0">
      <div className="p-3 border-b border-border flex items-center justify-between">
        <span className="text-xs font-semibold">Conversations</span>
        <button
          onClick={onNew}
          className="p-1.5 rounded-md hover:bg-muted transition-colors"
          aria-label="New conversation"
        >
          <MessageSquarePlus size={14} />
        </button>
      </div>
      <div className="flex-1 overflow-y-auto p-1.5">
        {conversations.length === 0 && (
          <p className="text-xs text-muted-foreground text-center py-6">No conversations yet</p>
        )}
        {conversations.map((c) => (
          <button
            key={c.id}
            onClick={() => onSelect(c.id)}
            className={cn(
              "group w-full text-left rounded-md px-3 py-2 mb-0.5 transition-colors",
              c.id === activeId ? "bg-primary/10" : "hover:bg-muted",
            )}
          >
            <p className="text-xs font-medium truncate">{c.title}</p>
            <p className="text-[10px] text-muted-foreground truncate mt-0.5">
              {c.message_count} messages
            </p>
            <button
              onClick={(e) => handleDelete(e, c.id)}
              className="absolute right-2 top-2 opacity-0 group-hover:opacity-100 p-0.5 text-muted-foreground hover:text-red-400"
              aria-label="Delete conversation"
            >
              <Trash2 size={12} />
            </button>
          </button>
        ))}
      </div>
    </div>
  );
}
