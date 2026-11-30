"use client";
import { AlertTriangle, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="grid min-h-dvh place-items-center bg-background p-6">
      <section className="animate-enter w-full max-w-md rounded-2xl border border-border bg-card p-7 text-center shadow-xl">
        <span className="mx-auto mb-4 grid size-11 place-items-center rounded-xl border border-danger/20 bg-danger/10 text-danger"><AlertTriangle size={20} /></span>
        <h1 className="text-lg font-semibold tracking-tight">This workspace hit a snag</h1>
        <p className="mt-2 text-sm leading-relaxed text-muted-foreground">Try loading the page again to continue.</p>
        <Button className="mt-5" onClick={reset}><RotateCcw size={14} />Try again</Button>
      </section>
    </main>
  );
}
