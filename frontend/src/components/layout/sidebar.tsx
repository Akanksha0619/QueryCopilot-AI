"use client";
import { Braces, ChevronDown, PanelLeftClose, PanelLeftOpen, Plus, Search, ShieldCheck, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ConversationList } from "@/components/history/conversation-list";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useChatStore } from "@/store/chat-store";

export function Sidebar() {
  const { sidebarCollapsed: collapsed, mobileOpen, select, set } = useChatStore();
  const [search, setSearch] = useState("");
  const asideRef = useRef<HTMLElement>(null);
  const closeMobile = () => set({ mobileOpen: false });
  const newChat = () => { select(null); setSearch(""); };
  useEffect(() => {
    if (!mobileOpen) return;
    const previousFocus = document.activeElement as HTMLElement | null;
    const oldOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    asideRef.current?.querySelector<HTMLElement>('button[aria-label="Close menu"]')?.focus();
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") { set({ mobileOpen: false }); return; }
      if (event.key !== "Tab" || !asideRef.current) return;
      const focusable = Array.from(asideRef.current.querySelectorAll<HTMLElement>("button:not(:disabled), input:not(:disabled), a[href]"))
        .filter((element) => element.getClientRects().length > 0);
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = oldOverflow;
      previousFocus?.focus();
    };
  }, [mobileOpen, set]);
  return (
    <>
      <button aria-label="Close navigation" aria-hidden={!mobileOpen} tabIndex={mobileOpen ? 0 : -1}
        className={cn("fixed inset-0 z-20 bg-black/60 backdrop-blur-sm transition-opacity md:hidden", mobileOpen ? "opacity-100" : "pointer-events-none opacity-0")}
        onClick={closeMobile} />
      <aside ref={asideRef} role={mobileOpen ? "dialog" : "complementary"} aria-modal={mobileOpen || undefined}
        aria-label={mobileOpen ? "Navigation menu" : "Sidebar"} className={cn(
        "fixed inset-y-0 left-0 z-30 flex w-[min(19rem,86vw)] flex-col border-r border-border bg-[#0c0e14] shadow-2xl transition-[width,transform] duration-200 ease-out md:relative md:z-auto md:w-[272px] md:translate-x-0 md:shadow-none",
        mobileOpen ? "translate-x-0" : "-translate-x-full",
        collapsed && "md:w-[76px]",
      )}>
        <div className="flex h-[68px] shrink-0 items-center gap-3 border-b border-border/80 px-4">
          <div className="grid size-9 shrink-0 place-items-center rounded-xl border border-primary/25 bg-primary/10 text-primary shadow-[inset_0_1px_0_hsl(0_0%_100%/0.06)]">
            <Braces size={19} strokeWidth={2.2} />
          </div>
          <span className={cn("min-w-0 flex-1 truncate text-[15px] font-semibold tracking-tight", collapsed && "md:hidden")}>CodeAgent</span>
          <Button variant="ghost" className="hidden size-8 px-0 text-muted-foreground hover:text-foreground md:inline-flex"
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            aria-expanded={!collapsed} onClick={() => set({ sidebarCollapsed: !collapsed })}>
            {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
          </Button>
          <Button variant="ghost" className="size-8 px-0 text-muted-foreground md:hidden" aria-label="Close menu" onClick={closeMobile}><X size={17} /></Button>
        </div>

        <div className={cn("px-3 pt-4", collapsed && "md:px-3")}>
          <Button className={cn("group h-10 w-full justify-start rounded-xl bg-primary px-3 font-semibold shadow-[0_6px_20px_hsl(var(--primary)/0.16)] transition hover:-translate-y-px hover:bg-primary/90 active:translate-y-0", collapsed && "md:justify-center md:px-0")}
            aria-label="New chat" title={collapsed ? "New chat" : undefined} onClick={newChat}>
            <Plus size={17} className="shrink-0" /><span className={cn("flex-1 text-left", collapsed && "md:hidden")}>New chat</span>
          </Button>
        </div>

        <div className={cn("mt-6 flex items-center px-4 pb-2", collapsed && "md:hidden")}>
          <span className="flex-1 text-[10px] font-semibold uppercase tracking-[0.17em] text-muted-foreground">Your workspace</span>
          <ChevronDown size={13} className="text-muted-foreground/70" />
        </div>
        <div className={cn("px-3 pb-2", collapsed && "md:hidden")}>
          <label className="relative block">
            <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
            <input aria-label="Search conversations" value={search} onChange={(event) => setSearch(event.target.value)}
              placeholder="Search conversations" className="h-9 w-full rounded-lg border border-border/80 bg-surface-soft pl-9 pr-3 text-xs text-foreground placeholder:text-muted-foreground/80 transition focus:border-primary/60 focus:outline-none focus:ring-2 focus:ring-primary/15" />
          </label>
        </div>
        <nav aria-label="Chat history" className={cn("min-h-0 flex-1 overflow-y-auto px-2 pb-3", collapsed && "md:hidden")}>
          <ConversationList searchText={search} onOpenConversation={closeMobile} />
        </nav>

        <div className={cn("border-t border-border/80 p-3", collapsed && "md:px-2")}>
          <div className={cn("flex items-center gap-3 rounded-xl bg-surface-soft px-2.5 py-2.5", collapsed && "md:justify-center md:px-0")}>
            <ShieldCheck size={17} className="shrink-0 text-success" />
            <div className={cn("min-w-0 flex-1", collapsed && "md:hidden")}>
              <p className="truncate text-xs font-medium text-foreground/90">Static checks only</p>
              <p className="truncate text-[10px] text-muted-foreground">Generated code is never run</p>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
