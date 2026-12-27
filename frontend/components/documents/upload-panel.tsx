"use client";

import { useState, useRef } from "react";
import { cn, uploadDocument } from "@/lib/utils";

interface Document {
  id: string;
  filename: string;
  status: string;
  num_chunks: number;
}

export function UploadPanel() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  async function handleUpload(files: FileList | null) {
    if (!files) return;
    setUploading(true);
    for (const file of Array.from(files)) {
      try {
        const doc = await uploadDocument(file);
        setDocuments((prev) => [doc, ...prev]);
      } catch {
        // silent for now
      }
    }
    setUploading(false);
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
      <div className="flex-1 overflow-y-auto p-2">
        {documents.length === 0 && (
          <p className="text-xs text-muted-foreground text-center py-8">
            No documents yet
          </p>
        )}
        {documents.map((doc) => (
          <div
            key={doc.id}
            className="rounded-lg p-3 mb-1 hover:bg-muted/50 transition-colors"
          >
            <p className="text-sm font-medium truncate">{doc.filename}</p>
            <p className="text-xs text-muted-foreground mt-0.5">
              {doc.status === "ready"
                ? `${doc.num_chunks} chunks`
                : doc.status}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
