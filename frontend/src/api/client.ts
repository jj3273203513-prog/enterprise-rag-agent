import axios from "axios";

export interface Reference {
  id: number;
  file_name: string;
  source: string;
  page: number | null;
  chunk_id: number;
  score: number;
  text_preview: string;
  item_type: "file" | "text" | "image" | "secret";
  knowledge_item_id: number | null;
  title: string | null;
  note: string | null;
  tags: string[];
  preview_url: string | null;
  is_sensitive: boolean;
  masked: boolean;
}

export interface ToolTraceItem {
  tool: string;
  input: string;
  output: string;
}

export interface ChatResult {
  session_id: number;
  answer: string;
  references: Reference[];
  tool_trace: ToolTraceItem[];
}

export interface DocumentItem {
  id: number;
  file_name: string;
  file_type: string;
  chunk_count: number;
  created_at: string;
}

export interface SessionItem {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface HistoryMessage {
  id: number;
  session_id: number;
  role: "user" | "assistant";
  content: string;
  references: Reference[];
  tool_trace: ToolTraceItem[];
  created_at: string;
}

export interface MemoryCreateResult {
  id: number;
  item_type: "text" | "image" | "secret";
  title: string;
  preview_url: string | null;
  message: string;
}

export interface MemoryItem {
  id: number;
  item_type: "text" | "image" | "secret";
  title: string;
  content_text: string | null;
  note: string;
  tags: string[];
  source_type: string;
  preview_url: string | null;
  mime_type: string | null;
  size_bytes: number | null;
  is_sensitive: boolean;
  masked: boolean;
  secret_hint: string | null;
  created_at: string;
  updated_at: string;
}

export interface MemorySearchResult {
  id: string;
  item_type: "file" | "text" | "image" | "secret";
  title: string;
  snippet: string;
  note: string | null;
  preview_url: string | null;
  tags: string[];
  score: number;
  created_at: string | null;
  is_sensitive: boolean;
  masked: boolean;
}

export interface SecretRevealResult {
  id: number;
  title: string;
  secret_content: string;
}

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

const api = axios.create({
  baseURL: apiBaseUrl,
  timeout: 60000,
});

export function assetUrl(path: string | null): string {
  if (!path) return "";
  if (/^https?:\/\//i.test(path)) return path;
  return `${apiBaseUrl.replace(/\/$/, "")}${path.startsWith("/") ? path : `/${path}`}`;
}

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    return error.response?.data?.detail || error.message;
  }
  return error instanceof Error ? error.message : "发生未知错误";
}

export default api;
