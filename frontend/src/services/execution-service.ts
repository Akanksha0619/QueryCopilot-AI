import { api } from "./api-client";
import type { OutputType, Validation } from "@/types/api";

export interface PythonResult { status: "success" | "failed" | "timed_out" | "output_limit" | "rejected"; stdout: string; stderr: string; error: string | null; exit_code: number | null; execution_time_ms: number; validation?: Validation | null }
export interface SqlResult { status: "success" | "failed" | "timed_out" | "rejected"; columns: string[]; rows: unknown[][]; row_count: number; execution_time_ms: number; truncated: boolean; error: string | null; validation?: Validation | null }
export interface EditResult { status: string; code: string | null; output_type: OutputType; message: string; validation?: Validation | null; retry_count: number }

export const executionService = {
  runPython: (code: string, stdin: string) => api<PythonResult>("/execution/python", { method: "POST", body: JSON.stringify({ code, stdin }) }),
  runSql: (query: string) => api<SqlResult>("/execution/sql", { method: "POST", body: JSON.stringify({ query, parameters: {} }) }),
  edit: (input: { conversation_id: string; message_id: string; instruction: string; current_code: string; idempotency_key: string }) => api<EditResult>("/execution/ai-edit", { method: "POST", body: JSON.stringify(input) }),
  save: (conversationId: string, messageId: string, code: string) => api<{ message_id: string; edited_code: string }>(`/execution/conversations/${conversationId}/messages/${messageId}/code`, { method: "PATCH", body: JSON.stringify({ code }) }),
};
