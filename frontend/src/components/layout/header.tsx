"use client";
import { useQuery } from "@tanstack/react-query";
import { Menu, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { chatService } from "@/services/chat-service";
import { useChatStore } from "@/store/chat-store";
import { cn } from "@/lib/utils";

export function Header() {
  const set = useChatStore((s) => s.set);
  const agents = useQuery({ queryKey: ["agents"], queryFn: chatService.agents });
  const mock = agents.data?.some((agent) => agent.is_mock);
  const connection = agents.isError ? "API unavailable" : agents.isPending ? "Connecting" : "API ready";
  return (
    <header className="z-10 flex min-h-[68px] shrink-0 items-center gap-3 border-b border-border/80 bg-background/90 px-3 backdrop-blur-xl sm:px-5">
      <Button variant="ghost" className="-ml-1 size-9 shrink-0 px-0 text-muted-foreground md:hidden" aria-label="Open menu" onClick={() => set({ mobileOpen: true })}><Menu size={19} /></Button>
      <div className="grid size-9 shrink-0 place-items-center rounded-xl border border-primary/20 bg-primary/10 text-primary md:hidden"><Sparkles size={17} /></div>
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <h1 className="truncate text-sm font-semibold tracking-tight sm:text-[15px]">Super Agent</h1>
          <span className="hidden items-center gap-1.5 rounded-full border border-border bg-surface-soft px-2 py-0.5 text-[10px] font-medium text-muted-foreground sm:inline-flex">
            <span className={cn("size-1.5 rounded-full", agents.isError ? "bg-danger" : agents.isPending ? "bg-warning animate-soft-pulse" : "bg-success")} />{connection}
          </span>
        </div>
        <p className="hidden truncate text-xs text-muted-foreground sm:block">Your AI-powered SQL and Python coding assistant</p>
      </div>
      {mock && <span className="ml-auto shrink-0 rounded-full border border-warning/25 bg-warning/10 px-2.5 py-1 text-[10px] font-medium text-warning">Mock provider</span>}
    </header>
  );
}
