"use client";

import { useState, useRef, type RefObject } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Star, glazeFor } from "@/components/zellij";
import { cn, uploadDocument, API_BASE, type DocumentItem } from "@/lib/utils";

interface Props {
  collectionId: string;
  documents: DocumentItem[];
  onChange: () => void;
  /** Shared so the start page can open the same file picker. */
  inputRef: RefObject<HTMLInputElement | null>;
}

const STATUS: Record<string, string> = {
  processing: "Reading",
  empty: "No text found",
  failed: "Could not be processed",
};

export function UploadPanel({ collectionId, documents, onChange, inputRef }: Props) {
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
      } catch {
        failed.push(file.name);
      }
    }
    if (failed.length) setError(`Not uploaded: ${failed.join(", ")}. Check the file size and try again.`);
    setUploading(false);
  }

  async function handleDelete(id: string) {
    const resp = await fetch(`${API_BASE}/documents/${id}`, { method: "DELETE" }).catch(() => null);
    if (resp?.ok) onChange();
    else setError("The document was not deleted. Try again.");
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
        accept=".pdf,.docx,.doc,.txt,.md,.csv,.html"
        onChange={(e) => { handleUpload(Array.from(e.target.files ?? [])); e.target.value = ""; }}
        className="hidden"
      />
      {error && (
        <p role="alert" className="mx-2 mb-2 rounded-md bg-[#a63a2b] px-3 py-2 text-sm text-white">{error}</p>
      )}
      {documents.length === 0 && (
        <p className="px-2 py-1 text-sm text-rail-muted">Drop PDF, Word, text, Markdown, CSV or HTML files here.</p>
      )}
      <ul>
        {documents.map((doc) => (
          <li key={doc.id} className="group flex items-center gap-2.5 rounded-md pl-2 transition-colors hover:bg-rail-raised">
            <Star
              size={14}
              color={glazeFor(doc.id).tile}
              className={cn("shrink-0", doc.status === "processing" && "star-turn")}
            />
            <div className="min-w-0 flex-1 py-1.5">
              <p className="truncate text-sm" title={doc.filename}>{doc.filename}</p>
              {doc.status !== "ready" && <p className="text-xs text-rail-muted">{STATUS[doc.status] ?? doc.status}</p>}
            </div>
            <button
              onClick={() => handleDelete(doc.id)}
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
