import { Braces, UserRound } from "lucide-react";
import { CodeViewer } from "@/components/code-editor/code-viewer";
import { ValidationPanel } from "@/components/code-editor/validation-panel";
import { cn } from "@/lib/utils";
import type { Message } from "@/types/api";

export function ChatMessage({ message, conversationId }: { message: Message; conversationId: string | null }) {
  const user = message.role === "user";
  const status = message.validation_status;
  const outputType = message.metadata.output_type;
  return (
    <article aria-label={user ? "Your message" : "Super Agent message"} className={cn("animate-enter flex min-w-0 gap-3", user && "justify-end")}>
      {!user && <div className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-xl border border-primary/20 bg-primary/10 text-primary"><Braces size={16} /></div>}
      <div className={cn("min-w-0", user ? "max-w-[88%] sm:max-w-[78%]" : "flex-1")}>
        <div className={cn("mb-1.5 flex items-center gap-2 px-1", user && "justify-end")}>
          <span className="text-[11px] font-semibold text-foreground/80">{user ? "You" : "Super Agent"}</span>
          <time dateTime={message.created_at} className="text-[10px] text-muted-foreground/80">
            {new Date(message.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
          </time>
        </div>
        <div className={cn("min-w-0 overflow-hidden rounded-2xl", user
          ? "rounded-tr-md border border-primary/20 bg-primary/[0.13] px-4 py-3 text-foreground"
          : "border border-border/90 bg-surface-raised/80 shadow-[0_8px_24px_hsl(0_0%_0%/0.10)]")}>
          {!user && <div className="px-4 pb-3 pt-4 sm:px-5">
            {status === "blocked" && <p className="mb-2 inline-flex rounded-md border border-danger/20 bg-danger/10 px-2 py-1 text-[11px] font-medium text-danger">Blocked by governance policy</p>}
            {status === "clarification" && <p className="mb-2 inline-flex rounded-md border border-warning/20 bg-warning/10 px-2 py-1 text-[11px] font-medium text-warning">Clarification needed</p>}
            {status === "error" && <p className="mb-2 inline-flex rounded-md border border-danger/20 bg-danger/10 px-2 py-1 text-[11px] font-medium text-danger">Request failed</p>}
            <p className="whitespace-pre-wrap break-words text-[13px] leading-6 text-foreground/90">{message.content}</p>
            {!!message.metadata.policy_reasons?.length && (
              <p className="mt-3 rounded-lg border border-warning/15 bg-warning/[0.05] p-3 text-xs text-warning/90">Policy review: {message.metadata.policy_reasons.join(", ")}</p>)}
          </div>}
          {user && <p className="whitespace-pre-wrap break-words text-[13px] leading-6">{message.content}</p>}
          {status === "approved" && message.generated_code && outputType && (
            <CodeViewer code={message.generated_code} language={outputType} id={message.id} conversationId={conversationId ?? ""} editedCode={message.edited_code} aiEditedCode={message.ai_edited_code} />)}
          {message.metadata.validation && <ValidationPanel validation={message.metadata.validation} />}
        </div>
      </div>
      {user && <div className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full border border-border bg-surface-raised text-muted-foreground"><UserRound size={15} /></div>}
    </article>
  );
}
