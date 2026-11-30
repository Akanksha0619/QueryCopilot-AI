"use client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { Toaster } from "sonner";

export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 5000 } } }));
  return (<QueryClientProvider client={client}>{children}<Toaster theme="dark" richColors position="top-right" closeButton
    toastOptions={{ classNames: { toast: "!rounded-xl !border !border-border !bg-surface-raised !text-foreground", title: "!text-sm", description: "!text-muted-foreground" } }} /></QueryClientProvider>);
}
