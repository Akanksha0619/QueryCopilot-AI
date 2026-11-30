"use client";
import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";

/** Native dialog: focus trapping and Escape handling come from the browser. */
export function Modal({ title, onClose, children, className, hideHeading = false }: { title: string; onClose: () => void; children: React.ReactNode; className?: string; hideHeading?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) {
      if (typeof dialog.showModal === "function") dialog.showModal();
      else dialog.setAttribute("open", "");
    }
  }, []);
  return (
    <dialog ref={ref} aria-label={title} onCancel={onClose}
      className={cn("w-[min(24rem,calc(100vw-2rem))] rounded-2xl border border-border bg-card p-5 text-foreground shadow-2xl backdrop:bg-black/65 backdrop:backdrop-blur-sm", className)}>
      {!hideHeading && <h2 className="mb-3 font-semibold">{title}</h2>}
      {children}
    </dialog>
  );
}
