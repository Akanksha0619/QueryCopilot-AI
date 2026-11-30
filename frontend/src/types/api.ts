export type OutputType = "sql" | "python";
export type Status = "approved" | "failed" | "blocked" | "clarification" | "error" | "conversation";

export interface ValidationIssue { code: string; message: string; line: number | null }
export interface Validation { passed: boolean; errors: ValidationIssue[]; warnings: ValidationIssue[]; checks: string[]; note: string }

export interface Conversation { id: string; title: string; status: string; created_at: string; updated_at: string }

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  requested_output: OutputType | null;
  generated_code: string | null;
  edited_code?: string | null;
  ai_edited_code?: string | null;
  validation_status: Status | null;
  metadata: { output_type?: OutputType | null; validation?: Validation | null; policy_reasons?: string[]; retry_count?: number };
  created_at: string;
}

export interface ChatRequest {
  conversation_id: string;
  message: string;
  requested_output: OutputType | null;
  input_mode: "text" | "voice";
  idempotency_key: string;
}

export interface ChatResponse { status: Status; message: string; code: string | null; conversation_id: string }
export interface AgentInfo { name: string; provider: string; is_mock: boolean }
