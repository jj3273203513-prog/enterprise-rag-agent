import axios from "axios";

export interface Reference {
  id: number;
  file_name: string;
  source: string;
  page: number | null;
  chunk_id: number;
  score: number;
  text_preview: string;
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

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000",
  timeout: 60000,
});

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    return error.response?.data?.detail || error.message;
  }
  return error instanceof Error ? error.message : "发生未知错误";
}

export default api;
