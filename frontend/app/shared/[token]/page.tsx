"use client";

import { use, useEffect, useState } from "react";
import Link from "next/link";
import { Message } from "@/components/chat/message";
import { SourceViewer, type SourceTarget } from "@/components/documents/source-viewer";
import { ThemeToggle } from "@/components/theme-toggle";
import { Star } from "@/components/zellij";
import { api, cn, type ConversationDetail } from "@/lib/utils";

export default function Shared({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const [detail, setDetail] = useState<ConversationDetail | null>(null);
  const [error, setError] = useState("");
  const [source, setSource] = useState<SourceTarget | null>(null);

  useEffect(() => {
    api<ConversationDetail>(`/shared/${token}`).then(setDetail).catch((e: Error) => setError(e.message));
  }, [token]);

  return (
    <main className="mx-auto max-w-5xl px-5 py-6 sm:px-8">
      <header className="mb-10 flex items-center gap-3">
        <Star size={26} color="#e3a008" />
        <Link href="/" className="font-display text-xl">Cognira</Link>
        <span className="ml-auto text-sm text-muted-foreground">Shared answer</span>
        <ThemeToggle />
      </header>
      {error && <p role="alert">{error}</p>}
      {detail?.messages.map((m, i) => (
        <div key={m.id} className={cn(m.role === "user" && i > 0 && "mt-12 border-t border-border pt-10")}>
          <Message
            message={{ role: m.role as "user" | "assistant", content: m.content, sources: m.sources }}
            id={`s${i}`}
            onOpenSource={setSource}
          />
        </div>
      ))}
      {source && <SourceViewer target={source} onClose={() => setSource(null)} />}
    </main>
  );
}
