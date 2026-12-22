"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  Award,
  Bell,
  Cloud,
  Command,
  FileEdit,
  FileText,
  Gauge,
  History,
  Image as ImageIcon,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Search,
  Settings,
  Sparkles,
  Sun,
  User,
} from "lucide-react";
import { clearAuthSession } from "@/lib/api";
import { useUIStore } from "@/stores/uiStore";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Overview Dashboard", icon: LayoutDashboard },
  { href: "/generator", label: "AI Content Generator", icon: Sparkles },
  { href: "/monitor", label: "Live Agent Studio", icon: Activity },
  { href: "/research", label: "Research Intelligence", icon: Search },
  { href: "/articles", label: "Content Library", icon: FileText },
  { href: "/images", label: "AI Image Studio", icon: ImageIcon },
  { href: "/quality", label: "SEO & Quality Reports", icon: Award },
  { href: "/cloud", label: "Cloud Monitor", icon: Cloud },
  { href: "/benchmarks", label: "Benchmarking", icon: Gauge },
  { href: "/history", label: "Execution History", icon: History },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    sidebarCollapsed,
    theme,
    commandPaletteOpen,
    toasts,
    toggleSidebar,
    setTheme,
    setCommandPaletteOpen,
    dismissToast,
  } = useUIStore();
  const [searchQuery, setSearchQuery] = useState("");

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandPaletteOpen(!commandPaletteOpen);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [commandPaletteOpen, setCommandPaletteOpen]);

  const handleLogout = () => {
    clearAuthSession();
    window.location.replace("/login");
  };

  const currentNav = NAV_ITEMS.find((n) => pathname === n.href || pathname.startsWith(n.href + "/"));
  const breadcrumb = pathname.startsWith("/articles/") ? "Article Editor" : currentNav?.label || "Workspace";

  return (
    <div className="flex min-h-screen overflow-x-hidden bg-[var(--bg)] text-[var(--text)]">
      <aside
        className={`${
          sidebarCollapsed ? "w-16" : "w-64"
        } border-r border-[var(--border)] bg-[var(--surface)] transition-all duration-150 flex flex-col shrink-0`}
      >
        <div className="flex items-center justify-between px-4 py-4 border-b border-[var(--border)]">
          {!sidebarCollapsed && (
            <Link href="/dashboard" className="font-semibold tracking-tight text-sm flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-full bg-[#4F46E5]" />
              ContentPulse
            </Link>
          )}
          <button
            onClick={toggleSidebar}
            aria-label="Toggle sidebar"
            className="p-1.5 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <Menu className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-2 space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || (item.href !== "/articles" && pathname.startsWith(item.href + "/")) || (item.href === "/articles" && pathname === "/articles");
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-3 py-2 rounded-md text-xs font-medium transition-colors ${
                  active
                    ? "bg-[#4F46E5] text-white"
                    : "text-[var(--muted)] hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-[var(--text)]"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
              </Link>
            );
          })}
          {pathname.startsWith("/articles/") && (
            <div className="flex items-center gap-3 px-3 py-2 rounded-md text-xs font-medium bg-[#4F46E5] text-white">
              <FileEdit className="h-4 w-4 shrink-0" />
              {!sidebarCollapsed && <span>Article Editor</span>}
            </div>
          )}
        </nav>

        <div className="p-3 border-t border-[var(--border)] space-y-1.5">
          <button
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            className="w-full flex items-center gap-2 text-xs text-[var(--muted)] hover:text-[var(--text)] px-1.5 py-1 rounded"
          >
            {theme === "dark" ? <Sun className="h-4 w-4 shrink-0" /> : <Moon className="h-4 w-4 shrink-0" />}
            {!sidebarCollapsed && <span>{theme === "dark" ? "Light mode" : "Dark mode"}</span>}
          </button>
          <button
            onClick={handleLogout}
            className="w-full flex items-center gap-2 text-xs text-[var(--muted)] hover:text-red-500 px-1.5 py-1 rounded"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!sidebarCollapsed && <span>Sign out</span>}
          </button>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="h-14 border-b border-[var(--border)] bg-[var(--surface)] px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2 text-xs text-[var(--muted)]">
            <Link href="/dashboard" className="hover:text-[var(--text)]">
              ContentPulse
            </Link>
            <span>/</span>
            <span className="font-medium text-[var(--text)]">{breadcrumb}</span>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => setCommandPaletteOpen(true)}
              className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-md border border-[var(--border)] text-xs text-[var(--muted)] hover:text-[var(--text)]"
            >
              <Command className="h-3.5 w-3.5" />
              <span>Quick jump</span>
              <kbd className="px-1 bg-slate-100 dark:bg-slate-800 rounded text-[10px]">Ctrl+K</kbd>
            </button>
            <Link href="/monitor" aria-label="Notifications" className="p-1.5 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800">
              <Bell className="h-4 w-4 text-[var(--muted)]" />
            </Link>
            <Link href="/settings" aria-label="Profile" className="p-1.5 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800">
              <User className="h-4 w-4 text-[var(--muted)]" />
            </Link>
          </div>
        </header>

        <main className="flex-1 min-w-0 p-6 md:p-8">{children}</main>
      </div>

      {commandPaletteOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/50 flex items-start justify-center pt-24 p-4"
          onClick={() => setCommandPaletteOpen(false)}
        >
          <div
            className="w-full max-w-md rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <input
              autoFocus
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Jump to page..."
              className="w-full px-3 py-2 rounded-md border border-[var(--border)] bg-transparent text-sm"
            />
            <div className="max-h-64 overflow-y-auto space-y-1">
              {NAV_ITEMS.filter((n) => n.label.toLowerCase().includes(searchQuery.toLowerCase())).map((n) => (
                <button
                  key={n.href}
                  onClick={() => {
                    setCommandPaletteOpen(false);
                    router.push(n.href);
                  }}
                  className="w-full text-left px-3 py-2 rounded-md text-sm hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center gap-2"
                >
                  <n.icon className="h-4 w-4 text-[#4F46E5]" />
                  {n.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {toasts.length > 0 && (
        <div className="fixed bottom-4 right-4 z-50 space-y-2">
          {toasts.map((t) => (
            <div
              key={t.id}
              onClick={() => dismissToast(t.id)}
              className={`px-4 py-2.5 rounded-lg text-xs font-medium text-white shadow-lg cursor-pointer ${
                t.kind === "error" ? "bg-[#EF4444]" : t.kind === "success" ? "bg-[#10B981]" : "bg-[#4F46E5]"
              }`}
            >
              {t.title}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
