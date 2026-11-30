"use client";
import { Pencil, Trash2 } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { titleSchema } from "@/lib/validators";
import { cn } from "@/lib/utils";
import type { Conversation } from "@/types/api";

interface Props {
  conversation: Conversation;
  active: boolean;
  onOpen: () => void;
  onRename: (title: string) => void;
  onDelete: () => void;
}

export function ConversationItem({ conversation, active, onOpen, onRename, onDelete }: Props) {
  const [dialog, setDialog] = useState<"rename" | "delete" | null>(null);
  const [title, setTitle] = useState(conversation.title);
  const parsed = titleSchema.safeParse(title);
  const close = () => setDialog(null);
  return (
    <li className={cn("group relative flex min-w-0 items-center rounded-xl border border-transparent transition-colors",
      active ? "border-primary/15 bg-primary/[0.09]" : "hover:bg-white/[0.035] focus-within:bg-white/[0.045]")}>
      {active && <span className="absolute bottom-2 left-0 top-2 w-0.5 rounded-full bg-primary" />}
      <button className="min-w-0 flex-1 truncate px-3 py-2.5 text-left text-xs text-foreground/80 transition-colors hover:text-foreground"
        aria-current={active ? "page" : undefined} title={conversation.title} onClick={onOpen}>{conversation.title}</button>
      <span className="mr-1 flex shrink-0 items-center opacity-60 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
        <Button variant="ghost" className="size-7 px-0 text-muted-foreground hover:text-foreground" title="Rename conversation"
          aria-label={`Rename ${conversation.title}`} onClick={() => { setTitle(conversation.title); setDialog("rename"); }}><Pencil size={13} /></Button>
        <Button variant="ghost" className="size-7 px-0 text-muted-foreground hover:text-danger" title="Delete conversation"
          aria-label={`Delete ${conversation.title}`} onClick={() => setDialog("delete")}><Trash2 size={13} /></Button>
      </span>
      {dialog === "rename" && (
        <Modal title="Rename conversation" onClose={close}>
          <form onSubmit={(event) => { event.preventDefault(); if (parsed.success) { onRename(parsed.data); close(); } }}>
            <label htmlFor="conversation-title" className="mb-2 block text-xs font-medium text-muted-foreground">Conversation name</label>
            <input id="conversation-title" autoFocus aria-label="Conversation title" value={title} onChange={(event) => setTitle(event.target.value)}
              className="h-10 w-full rounded-lg border border-border bg-surface-soft px-3 text-sm text-foreground placeholder:text-muted-foreground focus:border-primary/70 focus:outline-none focus:ring-2 focus:ring-primary/15" />
            {!parsed.success && <p role="alert" className="mt-2 text-xs text-danger">Enter a valid conversation title.</p>}
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={close}>Cancel</Button>
              <Button type="submit" disabled={!parsed.success}>Save</Button>
            </div>
          </form>
        </Modal>
      )}
      {dialog === "delete" && (
        <Modal title="Delete conversation?" onClose={close}>
          <p className="text-sm leading-relaxed text-muted-foreground">“{conversation.title}” and its messages will be permanently deleted. This action cannot be undone.</p>
          <div className="mt-5 flex justify-end gap-2">
            <Button variant="outline" onClick={close}>Cancel</Button>
            <Button variant="danger" onClick={() => { onDelete(); close(); }}>Delete</Button>
          </div>
        </Modal>
      )}
    </li>
  );
}
