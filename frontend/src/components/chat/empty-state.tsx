import { ArrowUpRight, Braces, Database, Sparkles } from "lucide-react";
import type { OutputType } from "@/types/api";

const examples: { type: OutputType; prompt: string }[] = [
  { type: "sql", prompt: "Generate a SQL query to retrieve monthly sales." },
  { type: "python", prompt: "Write Python code to find duplicate records." },
  { type: "python", prompt: "Create a function to calculate the second-largest number." },
  { type: "sql", prompt: "Generate a SQL query using multiple table joins." },
];

export function EmptyState({ onSuggestion }: { onSuggestion: (prompt: string, type: OutputType) => void }) {
  return (
    <section className="animate-enter mx-auto flex w-full max-w-3xl flex-col items-center px-4 pb-6 pt-8 text-center sm:pt-14" aria-labelledby="welcome-title">
      <div className="relative mb-6 grid size-[60px] place-items-center rounded-[20px] border border-primary/25 bg-primary/10 text-primary shadow-[0_0_50px_hsl(var(--primary)/0.12)]">
        <Sparkles size={25} />
        <span className="absolute -right-1 -top-1 size-3 rounded-full border-[3px] border-background bg-success" />
      </div>
      <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.22em] text-primary">Governed AI workspace</p>
      <h2 id="welcome-title" className="text-balance text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">Build smarter with CodeAgent.</h2>
      <p className="mt-3 max-w-xl text-pretty text-sm leading-relaxed text-muted-foreground sm:text-[15px]">Generate SQL queries and Python code through a governed AI workspace. Describe what you need, then review, edit, and test the result.</p>

      <div className="mt-8 grid w-full max-w-2xl grid-cols-1 gap-3 text-left sm:grid-cols-2">
        <div className="rounded-2xl border border-border/90 bg-surface-raised/80 p-4 transition-colors hover:border-primary/25">
          <div className="mb-3 grid size-9 place-items-center rounded-xl border border-cyan-300/15 bg-cyan-300/[0.08] text-cyan-200"><Database size={17} /></div>
          <h3 className="text-sm font-semibold">SQL generation</h3>
          <p className="mt-1 text-xs leading-relaxed text-muted-foreground">Build readable queries with schema-aware review and static validation.</p>
        </div>
        <div className="rounded-2xl border border-border/90 bg-surface-raised/80 p-4 transition-colors hover:border-primary/25">
          <div className="mb-3 grid size-9 place-items-center rounded-xl border border-violet-300/15 bg-violet-300/[0.08] text-violet-200"><Braces size={17} /></div>
          <h3 className="text-sm font-semibold">Python generation</h3>
          <p className="mt-1 text-xs leading-relaxed text-muted-foreground">Create focused Python snippets with governance checks before you use them.</p>
        </div>
      </div>

      <div className="mt-8 w-full max-w-2xl text-left">
        <p className="mb-2.5 px-1 text-[10px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">Start with an example</p>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {examples.map(({ type, prompt }) => (
            <button key={prompt} type="button" onClick={() => onSuggestion(prompt, type)}
              className="group flex min-h-12 items-center gap-3 rounded-xl border border-border/80 bg-surface-soft px-3.5 py-3 text-left text-xs leading-relaxed text-foreground/80 transition hover:border-primary/35 hover:bg-primary/[0.045] hover:text-foreground focus-visible:border-primary/50">
              <span className="shrink-0 rounded-md border border-border bg-surface-raised px-1.5 py-1 text-[9px] font-semibold uppercase tracking-wide text-muted-foreground">{type}</span>
              <span className="flex-1">{prompt}</span>
              <ArrowUpRight size={14} className="shrink-0 text-muted-foreground opacity-0 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:opacity-100" />
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
