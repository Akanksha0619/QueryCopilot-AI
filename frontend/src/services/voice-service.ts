import { api } from "./api-client";

export function transcribe(audio: Blob, filename: string) {
  const form = new FormData();
  form.append("file", audio, filename);
  return api<{ text: string }>("/voice/transcribe", { method: "POST", body: form });
}
