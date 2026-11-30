import type { AgentInfo, ChatRequest, ChatResponse } from "../types/api";
import { api } from "./api-client";

export const chatService = {
  send: (request: ChatRequest) => api<ChatResponse>("/chat", { method: "POST", body: JSON.stringify(request) }),
  agents: () => api<AgentInfo[]>("/agents"),
};
