import { create } from "zustand";
import type { OutputType } from "../types/api";

interface ChatState {
  activeId: string | null;
  outputType: OutputType | null; // never defaulted: the user chooses
  draft: string;
  inputMode: "text" | "voice";
  sidebarCollapsed: boolean;
  mobileOpen: boolean;
  select: (id: string | null) => void;
  set: (patch: Partial<Omit<ChatState, "select" | "set">>) => void;
}

export const useChatStore = create<ChatState>((set) => ({
  activeId: null, outputType: null, draft: "", inputMode: "text", sidebarCollapsed: false, mobileOpen: false,
  select: (activeId) => set({ activeId, outputType: null, draft: "", inputMode: "text", mobileOpen: false }),
  set: (patch) => set(patch),
}));
