"use client";
import { useEffect, useRef } from "react";
import type { Message } from "@/types/api";
import { ChatMessage } from "./chat-message";
import { TypingIndicator } from "./typing-indicator";

export function MessageList({ messages, pendingText, conversationId }: { messages: Message[]; pendingText: string | null; conversationId: string | null }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView?.({ block: "end" }); }, [messages.length, pendingText]);
  return (
    <div className="space-y-5 px-2 sm:px-3">
      {messages.map((m) => <ChatMessage key={m.id} message={m} conversationId={conversationId} />)}
      {pendingText && (<>
        <p className="ml-auto w-fit max-w-[85%] whitespace-pre-wrap break-words rounded-xl bg-primary/70 px-4 py-2 text-sm text-primary-foreground">{pendingText}</p>
        <TypingIndicator /></>)}
      <div ref={end} />
    </div>
  );
}
