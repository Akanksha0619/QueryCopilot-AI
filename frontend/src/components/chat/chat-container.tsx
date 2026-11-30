"use client";
import { Button } from "@/components/ui/button";
import { useChat, type Outgoing } from "@/hooks/use-chat";
import { useChatStore } from "@/store/chat-store";
import { ChatInput } from "./chat-input";
import { EmptyState } from "./empty-state";
import { MessageList } from "./message-list";

export function ChatContainer() {
  const { messages, send } = useChat();
  const activeId = useChatStore((s) => s.activeId);
  const set = useChatStore((s) => s.set);
  const out = send.variables;
  const here = !!out && (out.conversationId === activeId || out.conversationId === null);
  const dispatch = (outgoing: Outgoing) => send.mutate(outgoing, {
    onSuccess: (response) => {
      if (!new Set(["error", "clarification"]).has(response.status) &&
          useChatStore.getState().draft.trim() === outgoing.message) set({ draft: "", inputMode: "text" });
    },
  });
  const submit = () => {
    const state = useChatStore.getState();
    dispatch({ message: state.draft.trim(), outputType: state.outputType, inputMode: state.inputMode, conversationId: state.activeId });
  };
  const failure = send.isError ? send.error.message : send.data?.status === "error" ? send.data.message : null;
  const showWelcome = !send.isPending && !messages.isError && (!activeId || (!messages.isPending && messages.data?.length === 0));
  const selectSuggestion = (prompt: string, outputType: "sql" | "python") => {
    set({ draft: prompt, outputType, inputMode: "text" });
    document.getElementById("chat-prompt")?.focus();
  };

  return (
    <main className="mx-auto flex min-h-0 w-full max-w-[1440px] flex-1 flex-col px-2 pb-2 sm:px-5 sm:pb-4 lg:px-8">
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
        <div className="mx-auto flex min-h-full w-full max-w-4xl flex-col py-4 sm:py-6">
          {activeId && messages.isPending && (
            <div role="status" className="space-y-4 p-3">
              <span className="sr-only">Loading messages…</span>
              <div className="h-16 animate-pulse rounded-2xl border border-border/60 bg-surface-soft" />
              <div className="ml-auto h-24 w-3/4 animate-pulse rounded-2xl border border-border/60 bg-surface-soft" />
            </div>)}
          {messages.isError && <p role="alert" className="m-3 rounded-xl border border-danger/20 bg-danger/5 p-4 text-sm text-danger">{messages.error.message} <button className="ml-2 underline underline-offset-4" onClick={() => messages.refetch()}>Reload</button></p>}
          {showWelcome && <EmptyState onSuggestion={selectSuggestion} />}
          <MessageList messages={activeId ? messages.data ?? [] : []} pendingText={send.isPending && here ? out!.message : null} conversationId={activeId} />
          {failure && here && !send.isPending && (
            <div role="alert" className="mx-3 mt-4 flex flex-wrap items-center gap-3 rounded-xl border border-danger/20 bg-danger/5 p-4 text-sm text-danger">
              <span className="flex-1">{failure}</span>
              <Button variant="outline" onClick={() => dispatch({ ...out!, conversationId: activeId })}>Retry request</Button>
            </div>)}
        </div>
      </div>
      <div className="mx-auto w-full max-w-4xl pt-2">
        <ChatInput busy={send.isPending} onSend={submit} />
        <p className="mt-2 hidden text-center text-[10px] text-muted-foreground/70 sm:block">Review generated code and validation results. Python runs in an isolated sandbox; SQL runs against synthetic test data.</p>
      </div>
    </main>
  );
}
