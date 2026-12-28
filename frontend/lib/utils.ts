import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const API_BASE = "/api";

/** Call the API. Throws an Error with a message for the user, and asks for a login when needed. */
export async function api<T = void>(path: string, options: { method?: string; json?: unknown; body?: BodyInit } = {}): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}${path}`, {
      method: options.method ?? (options.json || options.body ? "POST" : "GET"),
      headers: options.json ? { "Content-Type": "application/json" } : undefined,
      body: options.json ? JSON.stringify(options.json) : options.body,
    });
  } catch {
    throw new Error("The server cannot be reached. Check your connection and try again.");
  }
  if (!resp.ok) throw new Error(await problem(resp));
  return resp.status === 204 ? (undefined as T) : resp.json();
}

async function problem(resp: Response) {
  if (resp.status === 401 && !/^\/(login|invite)/.test(location.pathname)) {
    location.assign(`/login?next=${encodeURIComponent(location.pathname)}`);
  }
  const body = await resp.json().catch(() => null);
  return typeof body?.detail === "string" ? body.detail : "Something went wrong. Try again.";
}

export interface User {
  id: string;
  email: string;
  name: string;
  is_admin: boolean;
  is_active: boolean;
}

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
  type: "sources" | "token" | "route" | "conversation_id" | "error";
  data: unknown;
}

export interface ConversationSummary {
  id: string;
  title: string;
  collection_id: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail {
  id: string;
  title: string;
  collection_id: string;
  share_token: string | null;
  messages: { id: string; role: string; content: string; sources: Source[]; created_at: string }[];
}

export interface DocumentItem {
  id: string;
  filename: string;
  status: string;
  num_chunks: number;
}

export interface CollectionItem {
  id: string;
  name: string;
  description: string;
  document_count: number;
  is_team: boolean;
  is_shared: boolean;
  can_manage: boolean;
  created_at: string;
}

export interface CollectionStats {
  collection_id: string;
  total_documents: number;
  total_chunks: number;
  total_conversations: number;
  total_messages: number;
}

export interface AskOptions {
  collectionId: string;
  conversationId?: string;
  history: ChatMessage[];
  documentIds: string[];
  /** Set to compare the picked documents. An empty text compares the main points. */
  compareFocus?: string;
}

export async function* streamChat(query: string, options: AskOptions): AsyncGenerator<StreamEvent> {
  const resp = await fetch(`${API_BASE}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query,
      collection_id: options.collectionId,
      conversation_id: options.conversationId || null,
      history: options.history.map((m) => ({ role: m.role, content: m.content })),
      document_ids: options.documentIds,
      mode: options.compareFocus === undefined ? "ask" : "compare",
      focus: options.compareFocus ?? "",
    }),
  });

  if (!resp.ok) throw new Error(await problem(resp));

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

export function uploadDocument(file: File, collectionId: string) {
  const form = new FormData();
  form.append("file", file);
  form.append("collection_id", collectionId);
  return api<DocumentItem>("/documents/upload", { body: form });
}
