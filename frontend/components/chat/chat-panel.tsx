"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { ChatInput } from "./chat-input";
import { Message } from "./message";
import { streamChat, type ChatMessage, type Source } from "@/lib/utils";

interface Props {
  collectionId: string;
  conversationId?: string;
  initialMessages?: ChatMessage[];
  onConversationId?: (id: string) => void;
}

export function ChatPanel({ collectionId, conversationId, initialMessages, onConversationId }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>(initialMessages || []);
  const [isStreaming, setIsStreaming] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setMessages(initialMessages || []);
  }, [initialMessages]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const handleSend = useCallback(async (query: string) => {
    const userMsg: ChatMessage = { role: "user", content: query };
    setMessages((prev) => [...prev, userMsg]);
    setIsStreaming(true);

    const assistantMsg: ChatMessage = { role: "assistant", content: "", sources: [] };
    setMessages((prev) => [...prev, assistantMsg]);

    try {
      for await (const event of streamChat(query, collectionId, messages, conversationId)) {
        if (event.type === "sources") {
          setMessages((prev) => {
            const updated = [...prev];
            const last = { ...updated[updated.length - 1] };
            last.sources = event.data as Source[];
            updated[updated.length - 1] = last;
            return updated;
          });
        } else if (event.type === "token") {
          setMessages((prev) => {
            const updated = [...prev];
            const last = { ...updated[updated.length - 1] };
            last.content += event.data as string;
            updated[updated.length - 1] = last;
            return updated;
          });
        } else if (event.type === "conversation_id") {
          onConversationId?.(event.data as string);
        }
      }
    } catch {
      setMessages((prev) => {
        const updated = [...prev];
        const last = { ...updated[updated.length - 1] };
        last.content = "An error occurred. Make sure the backend is running.";
        updated[updated.length - 1] = last;
        return updated;
      });
    } finally {
      setIsStreaming(false);
    }
  }, [messages, collectionId, conversationId, onConversationId]);

  return (
    <div className="flex flex-col h-full min-h-0">
      <div ref={scrollRef} className="flex-1 overflow-y-auto p-4">
        <div className="mx-auto max-w-3xl space-y-4">
          {messages.length === 0 && <EmptyState />}
          {messages.map((msg, i) => (
            <Message key={i} message={msg} />
          ))}
          {isStreaming && messages.length > 0 && messages[messages.length - 1].content === "" && (
            <div className="flex gap-1 px-4 py-3">
              <div className="w-2 h-2 rounded-full bg-primary/40 animate-bounce" style={{ animationDelay: "0ms" }} />
              <div className="w-2 h-2 rounded-full bg-primary/40 animate-bounce" style={{ animationDelay: "150ms" }} />
              <div className="w-2 h-2 rounded-full bg-primary/40 animate-bounce" style={{ animationDelay: "300ms" }} />
            </div>
          )}
        </div>
      </div>
      <ChatInput onSend={handleSend} disabled={isStreaming} />
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center h-[60vh] text-center">
      <div className="w-16 h-16 rounded-2xl bg-primary/10 flex items-center justify-center mb-6">
        <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.5" className="text-primary">
          <circle cx="12" cy="12" r="10" />
          <circle cx="12" cy="12" r="4" />
          <line x1="12" y1="2" x2="12" y2="6" />
          <line x1="12" y1="18" x2="12" y2="22" />
          <line x1="2" y1="12" x2="6" y2="12" />
          <line x1="18" y1="12" x2="22" y2="12" />
        </svg>
      </div>
      <h2 className="text-xl font-semibold mb-2">Ask your documents anything</h2>
      <p className="text-muted-foreground text-sm max-w-md">
        Upload documents in the sidebar, then ask questions. Cognira uses hybrid search
        and cross-encoder reranking to find the most relevant passages.
      </p>
    </div>
  );
}
