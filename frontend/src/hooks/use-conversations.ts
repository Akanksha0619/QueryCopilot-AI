"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { conversationService } from "@/services/conversation-service";
import { useChatStore } from "@/store/chat-store";

export function useConversations() {
  const client = useQueryClient();
  const refresh = () => client.invalidateQueries({ queryKey: ["conversations"] });
  const list = useQuery({ queryKey: ["conversations"], queryFn: conversationService.list });
  const rename = useMutation({
    mutationFn: ({ id, title }: { id: string; title: string }) => conversationService.rename(id, title),
    onSuccess: refresh,
    onError: (error: Error) => toast.error(error.message),
  });
  const remove = useMutation({
    mutationFn: conversationService.remove,
    onSuccess: (_, id) => {
      if (useChatStore.getState().activeId === id) useChatStore.getState().select(null);
      client.removeQueries({ queryKey: ["messages", id] });
      refresh();
      toast.success("Conversation deleted");
    },
    onError: (error: Error) => toast.error(error.message),
  });
  return { list, rename, remove };
}
