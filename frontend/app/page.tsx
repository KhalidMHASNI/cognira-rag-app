"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { ChatPanel } from "@/components/chat/chat-panel";
import { UploadPanel } from "@/components/documents/upload-panel";
import { ConversationSidebar } from "@/components/conversations/conversation-sidebar";
import { CollectionSelector } from "@/components/collections/collection-selector";
import { ThemeToggle } from "@/components/theme-toggle";
import { StatsBar } from "@/components/analytics/stats-bar";
import { Star } from "@/components/zellij";
import type { ChatMessage, ConversationDetail, CollectionStats, DocumentItem } from "@/lib/utils";
import { API_BASE, cn } from "@/lib/utils";
import { PanelLeft, SquarePen } from "lucide-react";

export default function Home() {
  const [collectionId, setCollectionId] = useState("default");
  const [conversationId, setConversationId] = useState<string | undefined>();
  const [loadedMessages, setLoadedMessages] = useState<ChatMessage[]>([]);
  const [session, setSession] = useState(0); // remounts the chat when another conversation opens
  const [savedVersion, setSavedVersion] = useState(0);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [docsVersion, setDocsVersion] = useState(0);
  const [stats, setStats] = useState<CollectionStats | null>(null);
  const [railOpen, setRailOpen] = useState<boolean | null>(null); // null: open on desktop, closed on phones
  const fileInputRef = useRef<HTMLInputElement>(null);

  const reloadDocuments = useCallback(() => setDocsVersion((v) => v + 1), []);
  const closeRailOnPhone = () => setRailOpen((open) => (window.innerWidth < 768 ? null : open));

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
      setSession((s) => s + 1);
      closeRailOnPhone();
    } catch {}
  }, []);

  const handleNewConversation = useCallback(() => {
    setConversationId(undefined);
    setLoadedMessages([]);
    setSession((s) => s + 1);
    closeRailOnPhone();
  }, []);

  const handleSaved = useCallback((id: string) => {
    setConversationId(id);
    setSavedVersion((v) => v + 1);
  }, []);

  useEffect(() => {
    let live = true;
    fetch(`${API_BASE}/documents?collection_id=${collectionId}`)
      .then((r) => (r.ok ? r.json() : []))
      .then((docs) => live && setDocuments(docs))
      .catch(() => {});
    fetch(`${API_BASE}/analytics/${collectionId}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((s) => live && setStats(s))
      .catch(() => {});
    return () => { live = false; };
  }, [collectionId, docsVersion]);

  const processing = documents.some((d) => d.status === "processing");
  useEffect(() => {
    if (!processing) return;
    const timer = setInterval(reloadDocuments, 3000);
    return () => clearInterval(timer);
  }, [processing, reloadDocuments]);

  return (
    <div className="flex h-dvh overflow-hidden">
      {railOpen && (
        <button
          aria-label="Close menu"
          onClick={() => setRailOpen(null)}
          className="fixed inset-0 z-30 bg-black/50 md:hidden"
        />
      )}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 w-72 shrink-0 flex-col bg-rail text-rail-foreground md:static",
          railOpen === null ? "hidden md:flex" : railOpen ? "flex" : "hidden",
        )}
      >
        <div className="flex items-center gap-3 px-5 pb-4 pt-5">
          <Star size={30} color="#e3a008" />
          <p className="font-display text-2xl leading-none">Cognira</p>
          <p lang="ar" className="ml-auto font-display text-2xl leading-none text-rail-muted">بصيرة</p>
        </div>
        <div className="px-3">
          <CollectionSelector
            value={collectionId}
            onChange={(id) => { setCollectionId(id); handleNewConversation(); }}
          />
        </div>
        <div className="flex-1 space-y-6 overflow-y-auto px-3 py-5">
          <UploadPanel
            collectionId={collectionId}
            documents={documents}
            onChange={reloadDocuments}
            inputRef={fileInputRef}
          />
          <ConversationSidebar
            collectionId={collectionId}
            activeId={conversationId}
            version={savedVersion}
            onSelect={loadConversation}
            onNew={handleNewConversation}
          />
        </div>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center gap-2 border-b border-border px-3">
          <button
            onClick={() => setRailOpen((open) => !(open ?? window.innerWidth >= 768))}
            className="rounded-md p-2 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
            aria-label="Show or hide the library"
          >
            <PanelLeft size={18} />
          </button>
          {stats && <StatsBar stats={stats} />}
          <div className="ml-auto flex items-center gap-1">
            <button
              onClick={handleNewConversation}
              className="flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors hover:bg-muted"
            >
              <SquarePen size={16} /> New question
            </button>
            <ThemeToggle />
          </div>
        </header>
        <ChatPanel
          key={session}
          collectionId={collectionId}
          conversationId={conversationId}
          initialMessages={loadedMessages}
          documents={documents}
          onConversationId={handleSaved}
          onAddDocuments={() => fileInputRef.current?.click()}
        />
      </main>
    </div>
  );
}
