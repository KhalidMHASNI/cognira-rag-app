"use client";

import ReactMarkdown from "react-markdown";
import { cn } from "@/lib/utils";
import type { ChatMessage, Source } from "@/lib/utils";

interface MessageProps {
  message: ChatMessage;
}

export function Message({ message }: MessageProps) {
  const isUser = message.role === "user";

  return (
    <div className={cn("flex gap-3", isUser ? "justify-end" : "justify-start")}>
      <div
        className={cn(
          "max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed",
          isUser
            ? "bg-primary text-primary-foreground"
            : "bg-muted text-foreground",
        )}
      >
        {isUser ? (
          <div className="whitespace-pre-wrap">{message.content}</div>
        ) : (
          <div className="prose prose-sm prose-invert max-w-none [&_p]:my-1 [&_ul]:my-1 [&_ol]:my-1">
            <ReactMarkdown>{message.content}</ReactMarkdown>
          </div>
        )}
        {message.sources && message.sources.length > 0 && (
          <SourceList sources={message.sources} />
        )}
      </div>
    </div>
  );
}

function SourceList({ sources }: { sources: Source[] }) {
  return (
    <div className="mt-3 border-t border-border/50 pt-2">
      <p className="text-xs font-medium text-muted-foreground mb-1.5">Sources</p>
      <div className="flex flex-wrap gap-1.5">
        {sources.map((source, i) => (
          <span
            key={source.chunk_id}
            className="inline-flex items-center gap-1 rounded-md bg-background/50 px-2 py-0.5 text-xs text-muted-foreground"
            title={source.content}
          >
            [{i + 1}] {source.filename}
            {source.page != null && ` p.${source.page}`}
          </span>
        ))}
      </div>
    </div>
  );
}
