"use client";

import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Download } from "lucide-react";
import { Modal } from "@/components/modal";
import { Star } from "@/components/zellij";
import { api, API_BASE } from "@/lib/utils";

export interface SourceTarget {
  documentId: string;
  filename: string;
  page?: number | null;
  quote?: string;
}

interface View {
  pages?: number;
  text?: string;
}

const ACTION = "rounded-md p-2 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground disabled:opacity-40";

/** The original document, opened where the citation points. */
export function SourceViewer({ target, onClose }: { target: SourceTarget; onClose: () => void }) {
  const [view, setView] = useState<View | null>(null);
  const [error, setError] = useState("");
  const [page, setPage] = useState(target.page ?? 1);
  const [loaded, setLoaded] = useState(0);
  const url = `/documents/${target.documentId}`;

  useEffect(() => {
    api<View>(`${url}/view`).then(setView).catch((e: Error) => setError(e.message));
  }, [url]);

  const quote = target.quote && page === (target.page ?? 1) ? `?quote=${encodeURIComponent(target.quote)}` : "";

  return (
    <Modal side title={target.filename} onClose={onClose}>
      <div className="flex items-center gap-1 border-b border-border px-4 py-1.5 text-sm">
        {view?.pages ? (
          <>
            <button className={ACTION} aria-label="Previous page" disabled={page <= 1} onClick={() => setPage(page - 1)}>
              <ChevronLeft size={18} />
            </button>
            <span className="tabular-nums">Page {page} of {view.pages}</span>
            <button className={ACTION} aria-label="Next page" disabled={page >= view.pages} onClick={() => setPage(page + 1)}>
              <ChevronRight size={18} />
            </button>
          </>
        ) : (
          <span className="px-1 text-muted-foreground">{view ? "Full text" : ""}</span>
        )}
        <a href={`${API_BASE}${url}/file`} className={`${ACTION} ml-auto flex items-center gap-2`}>
          <Download size={16} /> Download
        </a>
      </div>
      {target.quote && (
        <blockquote dir="auto" className="max-h-28 overflow-y-auto border-b border-border bg-[#e3a008]/15 px-5 py-3 text-sm leading-relaxed">
          {target.quote}
        </blockquote>
      )}
      <div className="min-h-0 flex-1 overflow-y-auto bg-muted p-4">
        {error && <p role="alert" className="p-6 text-center text-danger">{error}</p>}
        {!error && (!view || (view.pages && loaded !== page)) && (
          <p role="status" className="flex items-center justify-center gap-3 p-6 text-muted-foreground">
            <Star size={18} className="star-turn text-primary" /> Opening the document
          </p>
        )}
        {view?.pages && (
          // eslint-disable-next-line @next/next/no-img-element -- rendered by the API for this user
          <img
            key={page}
            src={`${API_BASE}${url}/pages/${page}${quote}`}
            alt={`Page ${page} of ${target.filename}`}
            onLoad={() => setLoaded(page)}
            onError={() => setError("This page cannot be shown.")}
            className="mx-auto w-full max-w-2xl bg-white shadow-md"
          />
        )}
        {view?.text !== undefined && <MarkedText text={view.text} quote={target.quote} />}
      </div>
    </Modal>
  );
}

function MarkedText({ text, quote }: { text: string; quote?: string }) {
  const mark = useRef<HTMLElement>(null);
  useEffect(() => mark.current?.scrollIntoView({ block: "center" }), []);

  // passages are stored with single spaces, the file may break lines anywhere
  const words = quote?.trim().split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const found = words ? new RegExp(words.join("\\s+")).exec(text) : null;

  return (
    <div dir="auto" className="mx-auto max-w-2xl whitespace-pre-wrap rounded-lg bg-card p-6 text-sm leading-relaxed shadow-md">
      {found ? (
        <>
          {text.slice(0, found.index)}
          <mark ref={mark} className="bg-[#e3a008]/40 text-inherit">{found[0]}</mark>
          {text.slice(found.index + found[0].length)}
        </>
      ) : text}
    </div>
  );
}
