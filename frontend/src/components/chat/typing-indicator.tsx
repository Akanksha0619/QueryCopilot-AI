import { Braces, Loader2 } from "lucide-react";

export function TypingIndicator() {
  return (
    <div role="status" className="animate-enter flex max-w-fit items-center gap-3 rounded-2xl border border-border bg-surface-raised px-4 py-3 text-sm text-muted-foreground">
      <span className="grid size-7 place-items-center rounded-lg border border-primary/20 bg-primary/10 text-primary"><Braces size={15} /></span>
      <span>Generating and validating</span><Loader2 size={14} className="animate-spin text-primary" />
    </div>
  );
}
