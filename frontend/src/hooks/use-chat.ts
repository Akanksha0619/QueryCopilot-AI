"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef } from "react";
import { chatService } from "@/services/chat-service";
import { conversationService } from "@/services/conversation-service";
import { useChatStore } from "@/store/chat-store";
import type { ChatRequest, OutputType } from "@/types/api";

export interface Outgoing { message: string; outputType: OutputType | null; inputMode: "text" | "voice"; conversationId: string | null }

export function useChat() {
  const client = useQueryClient();
  const activeId = useChatStore((s) => s.activeId);
  // Reused when the same send is retried, so the server can deduplicate it.
  const attempt = useRef<{ signature: string; request: ChatRequest } | null>(null);
  const messages = useQuery({
    queryKey: ["messages", activeId], queryFn: () => conversationService.messages(activeId!), enabled: !!activeId,
  });
  const send = useMutation({
    mutationFn: async (out: Outgoing) => {
      const signature = JSON.stringify([out.message, out.outputType, out.inputMode]);
      const prior = attempt.current;
      let request = prior?.signature === signature &&
        (out.conversationId === null || out.conversationId === prior.request.conversation_id) ? prior.request : null;
      if (!request) {
        let id = out.conversationId;
        if (!id) {
          id = (await conversationService.create()).id;
          // Only switch if the user has not navigated elsewhere meanwhile.
          if (useChatStore.getState().activeId === null) useChatStore.getState().set({ activeId: id });
        }
        request = { conversation_id: id, message: out.message, requested_output: out.outputType,
          input_mode: out.inputMode, idempotency_key: crypto.randomUUID() };
        attempt.current = { signature, request };
      }
      const response = await chatService.send(request);
      if (response.status !== "error") await client.invalidateQueries({ queryKey: ["messages", request.conversation_id] });
      attempt.current = null;
      return response;
    },
    onSettled: () => {
      client.invalidateQueries({ queryKey: ["conversations"] });
      client.invalidateQueries({ queryKey: ["messages"] });
    },
  });
  return { messages, send };
}
