"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { ChatPanel } from "@/components/chat/chat-panel";
import { ShareAnswer } from "@/components/chat/share-answer";
import { SourceViewer, type SourceTarget } from "@/components/documents/source-viewer";
import { UploadPanel } from "@/components/documents/upload-panel";
import { ConversationSidebar } from "@/components/conversations/conversation-sidebar";
import { CollectionSelector } from "@/components/collections/collection-selector";
import { ThemeToggle } from "@/components/theme-toggle";
import { StatsBar } from "@/components/analytics/stats-bar";
import { Star } from "@/components/zellij";
import type { ChatMessage, ConversationDetail, CollectionStats, DocumentItem, User } from "@/lib/utils";
import { api, cn } from "@/lib/utils";
import { PanelLeft, Settings, SquarePen } from "lucide-react";
import Link from "next/link";

export default function Home() {
  const [me, setMe] = useState<User | null>(null);
  const [problem, setProblem] = useState("");
  const [collectionId, setCollectionId] = useState("default");
  const [conversationId, setConversationId] = useState<string | undefined>();
  const [loadedMessages, setLoadedMessages] = useState<ChatMessage[]>([]);
  const [session, setSession] = useState(0); // remounts the chat when another conversation opens
  const [savedVersion, setSavedVersion] = useState(0);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [docsVersion, setDocsVersion] = useState(0);
  const [pickedIds, setPickedIds] = useState<string[]>([]);
  const [source, setSource] = useState<SourceTarget | null>(null);
  const [stats, setStats] = useState<CollectionStats | null>(null);
  const [railOpen, setRailOpen] = useState<boolean | null>(null); // null: open on desktop, closed on phones
  const fileInputRef = useRef<HTMLInputElement>(null);

  const reloadDocuments = useCallback(() => setDocsVersion((v) => v + 1), []);
  const closeRailOnPhone = () => setRailOpen((open) => (window.innerWidth < 768 ? null : open));

  // without a valid login, api() leads to the login page
  useEffect(() => {
    api<User>("/auth/me").then(setMe).catch((e: Error) => setProblem(e.message));
  }, []);

  const loadConversation = useCallback(async (id: string) => {
    try {
      const detail = await api<ConversationDetail>(`/conversations/${id}`);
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
    if (!me) return;
    let live = true;
    api<DocumentItem[]>(`/documents?collection_id=${collectionId}`)
      .then((docs) => { if (live) setDocuments(docs); })
      .catch(() => {});
    api<CollectionStats>(`/analytics/${collectionId}`)
      .then((s) => { if (live) setStats(s); })
      .catch(() => {});
    return () => { live = false; };
  }, [me, collectionId, docsVersion]);

  const processing = documents.some((d) => d.status === "processing");
  useEffect(() => {
    if (!processing) return;
    const timer = setInterval(reloadDocuments, 3000);
    return () => clearInterval(timer);
  }, [processing, reloadDocuments]);

  const picked = documents.filter((d) => pickedIds.includes(d.id));

  if (!me) return <p role="alert" className="p-8">{problem}</p>;

  return (
    <div className="flex h-dvh overflow-hidden print:block print:h-auto print:overflow-visible">
      {railOpen && (
        <button
          aria-label="Close menu"
          onClick={() => setRailOpen(null)}
          className="fixed inset-0 z-30 bg-black/50 md:hidden"
        />
      )}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 w-72 shrink-0 flex-col bg-rail text-rail-foreground md:static print:hidden!",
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
            me={me}
            value={collectionId}
            onChange={(id) => { setCollectionId(id); setPickedIds([]); handleNewConversation(); }}
          />
        </div>
        <div className="flex-1 space-y-6 overflow-y-auto px-3 py-5">
          <UploadPanel
            collectionId={collectionId}
            documents={documents}
            onChange={reloadDocuments}
            pickedIds={pickedIds}
            onPick={(id) => setPickedIds((ids) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]))}
            onOpen={setSource}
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
        <Link href="/settings" className="flex items-center gap-2 border-t border-rail-line px-5 py-4 text-sm transition-colors hover:bg-rail-raised">
          <span dir="auto" className="min-w-0 flex-1 truncate">{me.name}</span>
          <Settings size={16} className="text-rail-muted" aria-label="Settings" />
        </Link>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center gap-2 border-b border-border px-3 print:hidden">
          <button
            onClick={() => setRailOpen((open) => !(open ?? window.innerWidth >= 768))}
            className="rounded-md p-2 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
            aria-label="Show or hide the library"
          >
            <PanelLeft size={18} />
          </button>
          {stats && <StatsBar stats={stats} />}
          <div className="ml-auto flex items-center gap-1">
            {conversationId && <ShareAnswer key={conversationId} conversationId={conversationId} />}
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
          picked={picked}
          onClearPicked={() => setPickedIds([])}
          onOpenSource={setSource}
          onConversationId={handleSaved}
          onAddDocuments={() => fileInputRef.current?.click()}
        />
      </main>
      {source && <SourceViewer target={source} onClose={() => setSource(null)} />}
    </div>
  );
}
