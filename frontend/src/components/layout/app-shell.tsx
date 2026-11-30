"use client";
import { ChatContainer } from "@/components/chat/chat-container";
import { Header } from "./header";
import { Sidebar } from "./sidebar";

export function AppShell() {
  return (
    <div className="flex h-dvh min-h-0 overflow-hidden">
      <Sidebar />
      <div className="relative flex min-w-0 flex-1 flex-col"><Header /><ChatContainer /></div>
    </div>
  );
}
