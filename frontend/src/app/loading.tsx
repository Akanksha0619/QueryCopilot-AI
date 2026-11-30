import { Braces, Loader2 } from "lucide-react";

export default function Loading() {
  return (
    <main className="grid min-h-dvh place-items-center bg-background p-6">
      <div role="status" className="animate-enter flex flex-col items-center text-center">
        <span className="mb-4 grid size-12 place-items-center rounded-2xl border border-primary/20 bg-primary/10 text-primary"><Braces size={22} /></span>
        <Loader2 size={17} className="animate-spin text-primary" />
        <p className="mt-3 text-sm text-muted-foreground">Preparing your workspace…</p>
      </div>
    </main>
  );
}
