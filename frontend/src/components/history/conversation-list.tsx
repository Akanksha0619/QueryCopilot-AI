"use client";
import { MessageSquareText } from "lucide-react";
import { useConversations } from "@/hooks/use-conversations";
import { useChatStore } from "@/store/chat-store";
import { ConversationItem } from "./conversation-item";

export function ConversationList({ searchText = "", onOpenConversation }: { searchText?: string; onOpenConversation?: () => void }) {
  const { list, rename, remove } = useConversations();
  const activeId = useChatStore((s) => s.activeId);
  const select = useChatStore((s) => s.select);
  if (list.isPending) return <p role="status" className="px-3 py-5 text-xs text-muted-foreground">Loading conversations…</p>;
  if (list.isError) return (
    <div className="m-1 rounded-xl border border-danger/20 bg-danger/5 p-3">
      <p role="alert" className="text-xs text-danger">{list.error.message}</p>
      <button className="mt-2 text-xs font-medium text-foreground underline underline-offset-4" onClick={() => list.refetch()}>Try again</button>
    </div>);
  const query = searchText.trim().toLocaleLowerCase();
  const conversations = query ? list.data.filter((conversation) => conversation.title.toLocaleLowerCase().includes(query)) : list.data;
  if (!list.data.length) return (
    <div className="mx-1 mt-3 rounded-xl border border-dashed border-border px-3 py-5 text-center">
      <MessageSquareText size={17} className="mx-auto mb-2 text-muted-foreground/70" />
      <p className="text-xs font-medium text-foreground/80">Your history starts here</p>
      <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">Conversations will appear here after your first request.</p>
    </div>);
  if (!conversations.length) return <p className="px-3 py-5 text-center text-xs text-muted-foreground">No conversations match “{searchText}”.</p>;
  return (
    <>
      <p className="px-3 pb-2 pt-1 text-[10px] font-medium uppercase tracking-[0.14em] text-muted-foreground">Recent</p>
      <ul className="space-y-1">
        {conversations.map((conversation) => (
          <ConversationItem key={conversation.id} conversation={conversation} active={conversation.id === activeId}
            onOpen={() => { select(conversation.id); onOpenConversation?.(); }}
            onRename={(title) => rename.mutate({ id: conversation.id, title })}
            onDelete={() => remove.mutate(conversation.id)} />
        ))}
      </ul>
    </>);
}
