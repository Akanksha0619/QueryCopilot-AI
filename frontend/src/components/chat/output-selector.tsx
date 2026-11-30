import { Braces, Database, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { LANGUAGE_LABEL } from "@/lib/code-file";
import type { OutputType } from "@/types/api";

const options: { type: OutputType; icon: typeof Database }[] = [
  { type: "sql", icon: Database },
  { type: "python", icon: Braces },
];

export function OutputSelector({ value, onChange }: { value: OutputType | null; onChange: (v: OutputType | null) => void }) {
  return (
    <fieldset className="flex min-w-0 flex-wrap items-center gap-2">
      <legend className="sr-only">Output type</legend>
      <span className="mr-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">Generate</span>
      <div className="inline-flex rounded-xl border border-border bg-surface-soft p-1" role="radiogroup" aria-label="Choose output type">
        {options.map(({ type, icon: Icon }) => (
          <label key={type} className={cn("relative flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors focus-within:ring-2 focus-within:ring-primary/70",
            value === type ? "bg-primary/15 text-primary shadow-[inset_0_0_0_1px_hsl(var(--primary)/0.18)]" : "text-muted-foreground hover:text-foreground")}>
            <input type="radio" name="output-type" className="sr-only" checked={value === type} onChange={() => onChange(type)} />
            <Icon size={14} /><span>{LANGUAGE_LABEL[type]}</span>
          </label>))}
      </div>
      {value ? <span className="text-[10px] text-muted-foreground">{LANGUAGE_LABEL[value]} selected</span>
        : <span className="text-[10px] text-warning">Choose an output type</span>}
      {value && <button type="button" className="ml-auto inline-flex items-center gap-1 rounded-md px-2 py-1 text-[10px] text-muted-foreground transition hover:bg-white/5 hover:text-foreground"
        aria-label="Clear output type" onClick={() => onChange(null)}><X size={12} />Clear</button>}
    </fieldset>
  );
}
