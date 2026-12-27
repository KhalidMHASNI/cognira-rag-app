import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const API_BASE = "/api";

export interface Source {
  document_id: string;
  filename: string;
  chunk_id: string;
  content: string;
  score: number;
  page: number | null;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
}

export interface StreamEvent {
  type: "sources" | "token" | "route";
  data: unknown;
}

export async function* streamChat(
  query: string,
  collectionId: string = "default",
  history: ChatMessage[] = [],
): AsyncGenerator<StreamEvent> {
  const resp = await fetch(`${API_BASE}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query,
      collection_id: collectionId,
      history: history.map((m) => ({ role: m.role, content: m.content })),
    }),
  });

  if (!resp.ok) throw new Error(`Chat failed: ${resp.status}`);

  const reader = resp.body?.getReader();
  if (!reader) throw new Error("No response body");

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed.startsWith("data: ")) continue;
      const payload = trimmed.slice(6);
      if (payload === "[DONE]") return;
      yield JSON.parse(payload) as StreamEvent;
    }
  }
}

export async function uploadDocument(file: File, collectionId: string = "default") {
  const form = new FormData();
  form.append("file", file);
  form.append("collection_id", collectionId);

  const resp = await fetch(`${API_BASE}/documents/upload`, {
    method: "POST",
    body: form,
  });

  if (!resp.ok) throw new Error(`Upload failed: ${resp.status}`);
  return resp.json();
}
