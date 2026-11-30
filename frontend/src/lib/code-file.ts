import type { OutputType } from "../types/api";

export const LANGUAGE_LABEL: Record<OutputType, string> = { sql: "SQL", python: "Python" };

export function codeFileName(type: OutputType, id: string): string {
  const safe = id.replace(/[^a-zA-Z0-9]/g, "").slice(0, 8) || "code";
  return `generated-${safe}.${type === "sql" ? "sql" : "py"}`;
}

export function formatDuration(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}
