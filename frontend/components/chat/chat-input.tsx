"use client";

import { useState, useRef, type KeyboardEvent } from "react";
import { ArrowUp, Columns2, X } from "lucide-react";
import { Star, glazeFor } from "@/components/zellij";
import type { DocumentItem } from "@/lib/utils";

interface ChatInputProps {
  onSend: (message: string) => void;
  onCompare: (focus: string) => void;
  /** Documents picked in the library. */
  picked: DocumentItem[];
  onClearPicked: () => void;
  disabled?: boolean;
}

const MAX_COMPARED = 4;

export function ChatInput({ onSend, onCompare, picked, onClearPicked, disabled }: ChatInputProps) {
  const [input, setInput] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const canCompare = picked.length >= 2 && picked.length <= MAX_COMPARED;

  function submit(action: (text: string) => void) {
    action(input.trim());
    setInput("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";
  }

  function handleKeyDown(e: KeyboardEvent) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      if (!disabled && input.trim()) submit(onSend);
    }
  }

  function handleInput() {
    const el = textareaRef.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = Math.min(el.scrollHeight, 200) + "px";
    }
  }

  return (
    <div className="rounded-2xl border border-border bg-card p-2 shadow-sm transition-colors focus-within:border-primary">
      {picked.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 px-2 pb-2 pt-1 text-sm">
          <span className="text-muted-foreground">Only in</span>
          {picked.slice(0, MAX_COMPARED).map((doc) => (
            <span key={doc.id} className="flex max-w-48 items-center gap-1.5 rounded-md bg-muted px-2 py-1">
              <Star size={12} color={glazeFor(doc.id).tile} className="shrink-0" />
              <span className="truncate">{doc.filename}</span>
            </span>
          ))}
          {picked.length > MAX_COMPARED && <span>and {picked.length - MAX_COMPARED} more</span>}
          <button onClick={onClearPicked} aria-label="Search the whole collection again" className="rounded-md p-1 text-muted-foreground hover:bg-muted hover:text-foreground">
            <X size={14} />
          </button>
        </div>
      )}
      <div className="flex items-end gap-2">
        <textarea
          ref={textareaRef}
          value={input}
          onChange={(e) => { setInput(e.target.value); handleInput(); }}
          onKeyDown={handleKeyDown}
          placeholder={canCompare ? "Ask, or say what to compare" : "Ask a question"}
          aria-label="Your question"
          dir="auto"
          rows={1}
          maxLength={8000}
          className="min-w-0 flex-1 resize-none bg-transparent px-3 py-2 text-base placeholder:text-muted-foreground focus:outline-none"
        />
        {canCompare && (
          <button
            onClick={() => submit((text) => onCompare(text.slice(0, 1000)))}
            disabled={disabled}
            className="flex h-10 items-center gap-1.5 rounded-xl border border-primary px-4 text-sm font-semibold text-primary transition-colors hover:bg-primary hover:text-primary-foreground disabled:opacity-40"
          >
            <Columns2 size={16} /> Compare
          </button>
        )}
        <button
          onClick={() => submit(onSend)}
          disabled={disabled || !input.trim()}
          className="flex h-10 items-center gap-1.5 rounded-xl bg-primary px-4 text-sm font-semibold text-primary-foreground transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Ask <ArrowUp size={16} />
        </button>
      </div>
    </div>
  );
}
