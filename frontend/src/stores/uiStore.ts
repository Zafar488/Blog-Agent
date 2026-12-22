import { create } from "zustand";

export interface ToastItem {
  id: string;
  title: string;
  kind: "info" | "success" | "error";
}

interface UIState {
  sidebarCollapsed: boolean;
  theme: "light" | "dark";
  commandPaletteOpen: boolean;
  toasts: ToastItem[];
  toggleSidebar: () => void;
  setTheme: (theme: "light" | "dark") => void;
  setCommandPaletteOpen: (open: boolean) => void;
  pushToast: (title: string, kind?: ToastItem["kind"]) => void;
  dismissToast: (id: string) => void;
}

export const useUIStore = create<UIState>((set) => ({
  sidebarCollapsed: false,
  theme: "light",
  commandPaletteOpen: false,
  toasts: [],
  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  setTheme: (theme) => {
    if (typeof document !== "undefined") {
      document.documentElement.classList.toggle("dark", theme === "dark");
    }
    set({ theme });
  },
  setCommandPaletteOpen: (open) => set({ commandPaletteOpen: open }),
  pushToast: (title, kind = "info") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    set((s) => ({ toasts: [...s.toasts, { id, title, kind }] }));
    setTimeout(() => {
      set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) }));
    }, 4000);
  },
  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));
