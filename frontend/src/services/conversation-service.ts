import type { Conversation, Message } from "../types/api";
import { api } from "./api-client";

export const conversationService = {
  list: () => api<Conversation[]>("/conversations?limit=200"),
  create: () => api<Conversation>("/conversations", { method: "POST", body: JSON.stringify({}) }),
  messages: (id: string) => api<Message[]>(`/conversations/${id}/messages`),
  rename: (id: string, title: string) =>
    api<Conversation>(`/conversations/${id}`, { method: "PATCH", body: JSON.stringify({ title }) }),
  remove: (id: string) => api<void>(`/conversations/${id}`, { method: "DELETE" }),
};
