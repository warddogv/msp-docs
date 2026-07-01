import { supabase } from "./supabase";

const BASE = import.meta.env.VITE_API_BASE_URL;

export interface Source {
  document_id: string;
  document_title?: string | null;
  page_number: number;
  bbox: [number, number, number, number];
  page_image_url?: string | null;
  snippet: string;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources: Source[];
  created_at?: string;
}

export interface Conversation {
  id: string;
  title?: string | null;
  created_at?: string;
}

export interface DocumentItem {
  id: string;
  title: string;
  filename: string;
  status: string;
  page_count?: number | null;
  error?: string | null;
  created_at?: string;
}

async function authHeaders(): Promise<Record<string, string>> {
  const {
    data: { session },
  } = await supabase.auth.getSession();
  const token = session?.access_token;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = {
    ...(init.body && !(init.body instanceof FormData)
      ? { "Content-Type": "application/json" }
      : {}),
    ...(await authHeaders()),
    ...(init.headers || {}),
  };
  const res = await fetch(`${BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

export const api = {
  me: () => req<{ id: string; email: string; is_admin: boolean }>("/api/me"),

  // Documentos (admin)
  listDocuments: () => req<DocumentItem[]>("/api/documents"),
  getDocument: (id: string) => req<DocumentItem>(`/api/documents/${id}`),
  deleteDocument: (id: string) =>
    req<void>(`/api/documents/${id}`, { method: "DELETE" }),
  uploadDocument: (file: File, title?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (title) fd.append("title", title);
    return req<DocumentItem>("/api/documents", { method: "POST", body: fd });
  },

  // Conversaciones
  listConversations: () => req<Conversation[]>("/api/conversations"),
  createConversation: () =>
    req<Conversation>("/api/conversations", { method: "POST" }),
  listMessages: (cid: string) =>
    req<Message[]>(`/api/conversations/${cid}/messages`),
  ask: (cid: string, question: string) =>
    req<{ conversation_id: string; answer: string; sources: Source[] }>(
      `/api/conversations/${cid}/messages`,
      { method: "POST", body: JSON.stringify({ question }) }
    ),
};
