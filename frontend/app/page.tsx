"use client";

import { useState, useEffect, useCallback } from "react";
import { ChatPanel } from "@/components/chat/chat-panel";
import { UploadPanel } from "@/components/documents/upload-panel";
import { ConversationSidebar } from "@/components/conversations/conversation-sidebar";
import { CollectionSelector } from "@/components/collections/collection-selector";
import { ThemeToggle } from "@/components/theme-toggle";
import { StatsBar } from "@/components/analytics/stats-bar";
import type { ChatMessage, ConversationDetail, CollectionStats } from "@/lib/utils";
import { API_BASE } from "@/lib/utils";
import { Menu, X } from "lucide-react";

export default function Home() {
  const [collectionId, setCollectionId] = useState("default");
  const [conversationId, setConversationId] = useState<string | undefined>();
  const [loadedMessages, setLoadedMessages] = useState<ChatMessage[]>([]);
  const [stats, setStats] = useState<CollectionStats | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);

  const loadConversation = useCallback(async (id: string) => {
    try {
      const resp = await fetch(`${API_BASE}/conversations/${id}`);
      if (!resp.ok) return;
      const detail: ConversationDetail = await resp.json();
      setConversationId(detail.id);
      setCollectionId(detail.collection_id);
      setLoadedMessages(
        detail.messages.map((m) => ({
          role: m.role as "user" | "assistant",
          content: m.content,
          sources: m.sources,
        })),
      );
    } catch {}
  }, []);

  const handleNewConversation = useCallback(() => {
    setConversationId(undefined);
    setLoadedMessages([]);
  }, []);

  useEffect(() => {
    fetch(`${API_BASE}/analytics/${collectionId}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((s) => setStats(s))
      .catch(() => {});
  }, [collectionId]);

  return (
    <div className="flex h-screen overflow-hidden">
      {sidebarOpen && (
        <ConversationSidebar
          collectionId={collectionId}
          activeId={conversationId}
          onSelect={loadConversation}
          onNew={handleNewConversation}
        />
      )}

      <UploadPanel collectionId={collectionId} />

      <main className="flex-1 flex flex-col min-w-0">
        <header className="border-b border-border px-4 py-2.5 flex items-center gap-3 shrink-0">
          <button
            onClick={() => setSidebarOpen(!sidebarOpen)}
            className="p-1.5 rounded-md hover:bg-muted transition-colors"
            aria-label="Toggle sidebar"
          >
            {sidebarOpen ? <X size={18} /> : <Menu size={18} />}
          </button>
          <div className="w-8 h-8 rounded-lg bg-primary/10 flex items-center justify-center">
            <div className="w-3 h-3 rounded-full bg-primary" />
          </div>
          <div className="min-w-0">
            <h1 className="text-sm font-semibold">Cognira · بصيرة</h1>
            <p className="text-xs text-muted-foreground truncate">Intelligent RAG Platform</p>
          </div>
          <div className="ml-auto flex items-center gap-2">
            {stats && <StatsBar stats={stats} />}
            <CollectionSelector value={collectionId} onChange={setCollectionId} />
            <ThemeToggle />
          </div>
        </header>
        <ChatPanel
          collectionId={collectionId}
          conversationId={conversationId}
          initialMessages={loadedMessages}
          onConversationId={setConversationId}
        />
      </main>
    </div>
  );
}
