"use client";

import { useState, useRef, useEffect } from "react";
import { Trash2 } from "lucide-react";
import { cn, uploadDocument, API_BASE } from "@/lib/utils";

interface Document {
  id: string;
  filename: string;
  status: string;
  num_chunks: number;
}

interface Props {
  collectionId?: string;
}

export function UploadPanel({ collectionId = "default" }: Props) {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    fetch(`${API_BASE}/documents/?collection_id=${collectionId}`)
      .then((r) => (r.ok ? r.json() : []))
      .then((docs: Document[]) => setDocuments(docs))
      .catch(() => {});
  }, [collectionId]);

  async function handleUpload(files: FileList | null) {
    if (!files) return;
    setUploading(true);
    setError(null);
    for (const file of Array.from(files)) {
      try {
        const doc = await uploadDocument(file, collectionId);
        setDocuments((prev) => [doc, ...prev]);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Upload failed");
      }
    }
    setUploading(false);
  }

  async function handleDelete(id: string) {
    try {
      await fetch(`${API_BASE}/documents/${id}`, { method: "DELETE" });
      setDocuments((prev) => prev.filter((d) => d.id !== id));
    } catch {
      setError("Delete failed");
    }
  }

  return (
    <div className="w-72 border-r border-border bg-card flex flex-col h-full">
      <div className="p-4 border-b border-border">
        <h2 className="text-sm font-semibold mb-3">Documents</h2>
        <button
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading}
          className={cn(
            "w-full rounded-lg border border-dashed border-border py-3 px-4",
            "text-xs text-muted-foreground hover:border-primary/50 hover:text-primary",
            "transition-colors cursor-pointer",
            "disabled:opacity-50",
          )}
        >
          {uploading ? "Uploading..." : "Upload PDF, DOCX, TXT, MD, CSV"}
        </button>
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.doc,.txt,.md,.csv,.html"
          onChange={(e) => handleUpload(e.target.files)}
          className="hidden"
        />
      </div>
      {error && (
        <div className="mx-2 mt-2 rounded-md bg-red-500/10 px-3 py-2 text-xs text-red-400">
          {error}
          <button onClick={() => setError(null)} className="ml-2 underline">dismiss</button>
        </div>
      )}
      <div className="flex-1 overflow-y-auto p-2">
        {documents.length === 0 && (
          <p className="text-xs text-muted-foreground text-center py-8">
            No documents yet
          </p>
        )}
        {documents.map((doc) => (
          <div
            key={doc.id}
            className="group rounded-lg p-3 mb-1 hover:bg-muted/50 transition-colors flex items-start justify-between"
          >
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium truncate">{doc.filename}</p>
              <p className="text-xs text-muted-foreground mt-0.5">
                {doc.status === "ready"
                  ? `${doc.num_chunks} chunks`
                  : doc.status}
              </p>
            </div>
            <button
              onClick={() => handleDelete(doc.id)}
              className="opacity-0 group-hover:opacity-100 p-1 text-muted-foreground hover:text-red-400 transition-opacity"
              aria-label={`Delete ${doc.filename}`}
            >
              <Trash2 size={14} />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
