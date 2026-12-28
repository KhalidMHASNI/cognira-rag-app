"use client";

import { useEffect, useRef } from "react";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";

interface Props {
  title: string;
  onClose: () => void;
  /** A tall panel at the side instead of a small window in the middle. */
  side?: boolean;
  children: React.ReactNode;
}

export function Modal({ title, onClose, side, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog?.open) dialog?.showModal();
    return () => dialog?.close();
  }, []);

  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => { e.preventDefault(); onClose(); }}
      onClick={(e) => { if (e.target === ref.current) onClose(); }}
      className={cn(
        "bg-card text-foreground backdrop:bg-black/50 print:hidden",
        side
          ? "ml-auto h-dvh max-h-none w-full max-w-3xl"
          : "m-auto w-[calc(100%-2rem)] max-w-md rounded-xl",
      )}
    >
      <div className={cn("flex flex-col", side && "h-full")}>
        <header className="flex items-center gap-3 border-b border-border px-5 py-3">
          <h2 className="min-w-0 flex-1 truncate font-semibold" dir="auto">{title}</h2>
          <button onClick={onClose} aria-label="Close" className="rounded-md p-2 text-muted-foreground hover:bg-muted hover:text-foreground">
            <X size={18} />
          </button>
        </header>
        {children}
      </div>
    </dialog>
  );
}
