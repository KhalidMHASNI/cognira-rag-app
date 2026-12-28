"use client";

import { useState, useRef, useEffect } from "react";
import { Plus } from "lucide-react";
import type { SourceTarget } from "@/components/documents/source-viewer";
import { Mosaic } from "@/components/zellij";
import { ChatInput } from "./chat-input";
import { Message } from "./message";
import { cn, streamChat, type ChatMessage, type DocumentItem, type Source } from "@/lib/utils";

interface Props {
  collectionId: string;
  conversationId?: string;
  initialMessages: ChatMessage[];
  documents: DocumentItem[];
  picked: DocumentItem[];
  onClearPicked: () => void;
  onOpenSource: (target: SourceTarget) => void;
  onConversationId: (id: string) => void;
  onAddDocuments: () => void;
}

const STARTERS = [
  "Summarize the key points",
  "List every date and deadline mentioned",
  "Where do these documents disagree?",
];

export function ChatPanel({
  collectionId, conversationId, initialMessages, documents, picked, onClearPicked, onOpenSource,
  onConversationId, onAddDocuments,
}: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>(initialMessages);
  const [isStreaming, setIsStreaming] = useState(false);
  const lastQuestionRef = useRef<HTMLDivElement>(null);
  const live = useRef(true);

  useEffect(() => {
    live.current = true;
    return () => { live.current = false; };
  }, []);

  // keep the question on top while its answer is written below
  useEffect(() => {
    lastQuestionRef.current?.scrollIntoView({ block: "start" });
  }, [messages.length]);

  function updateAnswer(change: (last: ChatMessage) => ChatMessage) {
    setMessages((prev) => [...prev.slice(0, -1), change(prev[prev.length - 1])]);
  }

  function handleCompare(focus: string) {
    const names = picked.map((d) => d.filename);
    const list = `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
    handleSend(`Compare ${list}${focus ? `: ${focus}` : ""}`, focus);
  }

  async function handleSend(query: string, compareFocus?: string) {
    setMessages((prev) => [
      ...prev,
      { role: "user", content: query },
      { role: "assistant", content: "", sources: [] },
    ]);
    setIsStreaming(true);

    try {
      for await (const event of streamChat(query, {
        collectionId, conversationId, compareFocus,
        history: messages,
        documentIds: picked.map((d) => d.id),
      })) {
        if (!live.current) return; // another conversation was opened meanwhile
        if (event.type === "sources") {
          updateAnswer((last) => ({ ...last, sources: event.data as Source[] }));
        } else if (event.type === "token") {
          updateAnswer((last) => ({ ...last, content: last.content + (event.data as string) }));
        } else if (event.type === "conversation_id") {
          onConversationId(event.data as string);
        } else if (event.type === "error") {
          throw new Error("The answer could not be completed. Try again, or ask an admin to check the AI status in Settings.");
        }
      }
    } catch (e) {
      const note = (e as Error).message;
      updateAnswer((last) => ({ ...last, content: last.content ? `${last.content}\n\n${note}` : note }));
    } finally {
      setIsStreaming(false);
    }
  }

  const empty = messages.length === 0;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex-1 overflow-y-auto print:overflow-visible">
        {empty ? (
          <Start documents={documents} onAsk={(query) => handleSend(query)} onAddDocuments={onAddDocuments} />
        ) : (
          <div className="mx-auto max-w-5xl px-5 py-8 sm:px-8">
            {messages.map((msg, i) => (
              <div
                key={i}
                ref={i === messages.length - 2 ? lastQuestionRef : undefined}
                className={cn(
                  msg.role === "user" && i > 0 && "mt-12 border-t border-border pt-10",
                  i > 1 && i === messages.length - 1 && "min-h-[calc(100dvh-18rem)] print:min-h-0",
                )}
              >
                <Message message={msg} id={`s${i}`} pending={isStreaming && i === messages.length - 1} onOpenSource={onOpenSource} />
              </div>
            ))}
          </div>
        )}
      </div>
      <div className="mx-auto w-full max-w-5xl px-5 pb-5 pt-2 print:hidden sm:px-8">
        <ChatInput 
          onSend={(query) => handleSend(query)}
          onCompare={handleCompare}
          picked={picked}
          onClearPicked={onClearPicked}
          disabled={isStreaming}
        />
      </div>
    </div>
  );
}

function Start({ documents, onAsk, onAddDocuments }: {
  documents: DocumentItem[];
  onAsk: (query: string) => void;
  onAddDocuments: () => void;
}) {
  const hasDocuments = documents.length > 0;
  return (
    <div className="flex min-h-full flex-col">
      <div className="h-[38vh] min-h-52 shrink-0">
        <Mosaic documents={documents} />
      </div>
      <div className="mx-auto w-full max-w-5xl px-5 py-8 sm:px-8 sm:py-10">
        <h1 className="max-w-2xl text-balance font-display text-4xl leading-tight sm:text-5xl">
          {hasDocuments ? "What do you want to know?" : "Every document sets a star"}
        </h1>
        <p className="mt-4 max-w-[60ch] text-base leading-relaxed text-muted-foreground">
          {hasDocuments
            ? "Answers are written from your documents only. Each citation carries the colour of the document it came from, so you can check it."
            : "Add your first file to begin the pattern. Then ask a question, and Cognira answers with the exact passages it used."}
        </p>
        {hasDocuments ? (
          <ul className="mt-6 flex flex-wrap gap-2">
            {STARTERS.map((q) => (
              <li key={q}>
                <button
                  onClick={() => onAsk(q)}
                  className="rounded-lg border border-border bg-card px-4 py-2.5 text-sm transition-colors hover:border-primary hover:text-primary"
                >
                  {q}
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <button
            onClick={onAddDocuments}
            className="mt-6 flex items-center gap-2 rounded-lg bg-primary px-5 py-3 text-sm font-semibold text-primary-foreground transition-opacity hover:opacity-90"
          >
            <Plus size={16} /> Add documents
          </button>
        )}
      </div>
    </div>
  );
}
