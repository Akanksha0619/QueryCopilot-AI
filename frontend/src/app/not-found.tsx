import Link from "next/link";
import { ArrowLeft, Braces } from "lucide-react";

export default function NotFound() {
  return (
    <main className="grid min-h-dvh place-items-center bg-background p-6">
      <section className="animate-enter w-full max-w-md rounded-2xl border border-border bg-card p-7 text-center shadow-xl">
        <span className="mx-auto mb-4 grid size-11 place-items-center rounded-xl border border-primary/20 bg-primary/10 text-primary"><Braces size={20} /></span>
        <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-primary">404 · Not found</p>
        <h1 className="mt-2 text-lg font-semibold tracking-tight">This page isn’t in the workspace</h1>
        <p className="mt-2 text-sm leading-relaxed text-muted-foreground">The address may have changed or the page may no longer exist.</p>
        <Link href="/" className="mt-5 inline-flex min-h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground transition hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"><ArrowLeft size={15} />Back to CodeAgent</Link>
      </section>
    </main>
  );
}
