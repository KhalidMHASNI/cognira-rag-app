"use client";

import { useState, useRef, type RefObject } from "react";
import { Check, Plus, RotateCw, Trash2 } from "lucide-react";
import { Star, glazeFor } from "@/components/zellij";
import { api, cn, uploadDocument, type DocumentItem } from "@/lib/utils";
import type { SourceTarget } from "./source-viewer";

interface Props {
  collectionId: string;
  documents: DocumentItem[];
  onChange: () => void;
  pickedIds: string[];
  onPick: (id: string) => void;
  onOpen: (target: SourceTarget) => void;
  /** Shared so the start page can open the same file picker. */
  inputRef: RefObject<HTMLInputElement | null>;
}

const STATUS: Record<string, string> = {
  processing: "Reading",
  empty: "No text found",
  failed: "Could not be processed",
};

export function UploadPanel({
  collectionId, documents, onChange, pickedIds, onPick, onOpen, inputRef,
}: Props) {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const depth = useRef(0); // dragenter and dragleave also fire for children

  async function handleUpload(files: File[]) {
    if (!files.length) return;
    setUploading(true);
    setError(null);
    const failed: string[] = [];
    for (const file of files) {
      try {
        await uploadDocument(file, collectionId);
        onChange();
      } catch (e) {
        failed.push(`${file.name}: ${(e as Error).message}`);
      }
    }
    if (failed.length) setError(failed.join("\n"));
    setUploading(false);
  }

  async function change(path: string, method: string) {
    setError(null);
    try {
      await api(`/documents/${path}`, { method });
      onChange();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <section
      onDragEnter={(e) => { e.preventDefault(); depth.current += 1; setDragging(true); }}
      onDragOver={(e) => e.preventDefault()}
      onDragLeave={() => { depth.current -= 1; if (depth.current === 0) setDragging(false); }}
      onDrop={(e) => {
        e.preventDefault();
        depth.current = 0;
        setDragging(false);
        handleUpload(Array.from(e.dataTransfer.files));
      }}
      className={cn("rounded-lg", dragging && "bg-rail-raised outline-2 outline-dashed outline-rail-muted")}
    >
      <div className="flex items-center justify-between px-2 pb-1">
        <h2 className="text-sm font-semibold">Library</h2>
        <button
          onClick={() => inputRef.current?.click()}
          disabled={uploading}
          className="flex items-center gap-1 rounded-md px-2 py-1 text-sm text-rail-muted transition-colors hover:bg-rail-raised hover:text-white disabled:opacity-60"
        >
          <Plus size={14} /> {uploading ? "Uploading" : "Add"}
        </button>
      </div>
      <input
        ref={inputRef}
        type="file"
        multiple
        accept=".pdf,.docx,.txt,.md,.csv,.html,.png,.jpg,.jpeg,.tif,.tiff"
        onChange={(e) => { handleUpload(Array.from(e.target.files ?? [])); e.target.value = ""; }}
        className="hidden"
      />
      {error && (
        <p role="alert" className="mx-2 mb-2 whitespace-pre-line break-words rounded-md bg-[#a63a2b] px-3 py-2 text-sm text-white">{error}</p>
      )}
      {documents.length === 0 && (
        <p className="px-2 py-1 text-sm text-rail-muted">Drop PDF, Word, text, CSV or HTML files here. Scans and photos work too.</p>
      )}
      {documents.length > 1 && pickedIds.length === 0 && (
        <p className="px-2 pb-1 text-xs text-rail-muted">Click the stars to compare documents.</p>
      )}
      <ul>
        {documents.map((doc) => (
          <li key={doc.id} className="group flex items-center rounded-md transition-colors hover:bg-rail-raised">
            <button
              onClick={() => onPick(doc.id)}
              disabled={doc.status !== "ready"}
              aria-pressed={pickedIds.includes(doc.id)}
              title="Pick, to ask only this document or to compare"
              aria-label={`Pick ${doc.filename}`}
              className="relative grid size-8 shrink-0 place-items-center"
            >
              <Star
                size={pickedIds.includes(doc.id) ? 22 : 14}
                color={glazeFor(doc.id).tile}
                className={cn("col-start-1 row-start-1", doc.status === "processing" && "star-turn")}
              />
              {pickedIds.includes(doc.id) && (
                <Check size={12} strokeWidth={3.5} color={glazeFor(doc.id).ink} className="col-start-1 row-start-1" />
              )}
            </button>
            <button
              onClick={() => onOpen({ documentId: doc.id, filename: doc.filename })}
              title={doc.filename}
              className="min-w-0 flex-1 py-1.5 text-start"
            >
              <span dir="auto" className="block truncate text-sm">{doc.filename}</span>
              {doc.status !== "ready" && <span className="block text-xs text-rail-muted">{STATUS[doc.status] ?? doc.status}</span>}
            </button>
            {doc.status === "failed" && (
              <button onClick={() => change(`${doc.id}/retry`, "POST")} aria-label={`Try ${doc.filename} again`} className="p-2 text-rail-muted hover:text-white">
                <RotateCw size={14} />
              </button>
            )}
            <button
              onClick={() => change(doc.id, "DELETE")}
              className="p-2 text-rail-muted opacity-0 transition-opacity hover:text-white focus-visible:opacity-100 group-hover:opacity-100 [@media(hover:none)]:opacity-100"
              aria-label={`Delete ${doc.filename}`}
            >
              <Trash2 size={14} />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
