"use client";
import { ArrowUp, Keyboard, Send } from "lucide-react";
import { VoiceRecorder } from "@/components/voice/voice-recorder";
import { Button } from "@/components/ui/button";
import { messageSchema } from "@/lib/validators";
import { useChatStore } from "@/store/chat-store";
import { OutputSelector } from "./output-selector";

export function ChatInput({ busy, onSend }: { busy: boolean; onSend: () => void }) {
  const { draft, outputType, inputMode, set } = useChatStore();
  const parsed = messageSchema.safeParse(draft);
  const canSend = parsed.success && outputType !== null && !busy;
  const submit = () => { if (canSend) onSend(); };
  return (
    <form className="rounded-2xl border border-border bg-surface-raised/95 p-3 shadow-[0_16px_50px_hsl(0_0%_0%/0.28)] transition-colors focus-within:border-primary/35 sm:p-4" onSubmit={(event) => { event.preventDefault(); submit(); }}>
      <OutputSelector value={outputType} onChange={(value) => set({ outputType: value })} />
      <label htmlFor="chat-prompt" className="sr-only">Describe what you need</label>
      <textarea id="chat-prompt" aria-label="Describe what you need" rows={3} value={draft}
        placeholder={outputType ? `Describe the ${outputType === "sql" ? "query" : "Python code"} you need…` : "Choose SQL or Python, then describe what you need…"}
        className="mt-3 min-h-[78px] w-full resize-y rounded-xl border border-transparent bg-surface-soft/70 px-3.5 py-3 text-[13px] leading-6 text-foreground placeholder:text-muted-foreground/80 transition focus:border-primary/20 focus:bg-surface-soft focus:outline-none focus:ring-2 focus:ring-primary/10 sm:min-h-[88px] sm:px-4"
        onChange={(event) => set({ draft: event.target.value, inputMode: "text" })}
        onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); submit(); } }} />
      <div className="mt-2 flex min-h-5 items-center justify-between gap-2 px-1">
        <div className="min-w-0">
          {inputMode === "voice" && <p role="status" className="truncate text-[10px] text-success">Voice transcript sent through the selected workflow.</p>}
          {draft && !parsed.success && <p role="alert" className="text-[10px] text-danger">{parsed.error.issues[0].message}</p>}
          {!outputType && <p className="text-[10px] text-warning">Select SQL or Python before submitting.</p>}
        </div>
        <span className="hidden shrink-0 items-center gap-1 text-[10px] text-muted-foreground/70 sm:inline-flex"><Keyboard size={12} />Enter to send · Shift + Enter for a new line</span>
      </div>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-border/75 pt-3">
        <VoiceRecorder disabled={busy || !outputType} onTranscript={(text) => {
          set({ draft: text, inputMode: "voice" });
          onSend();
        }} />
        <Button type="submit" disabled={!canSend} aria-label="Send message"
          className="h-10 min-w-[102px] rounded-xl bg-primary px-4 font-semibold text-primary-foreground shadow-[0_5px_18px_hsl(var(--primary)/0.19)] transition hover:-translate-y-px hover:bg-primary/90 active:translate-y-0">
          <span>Send</span><ArrowUp size={16} className="hidden sm:block" /><Send size={15} className="sm:hidden" />
        </Button>
      </div>
    </form>
  );
}
