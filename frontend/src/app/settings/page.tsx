"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface HealthResp {
  status: string;
  services: { service: string; configured: boolean; status: string; latency_ms: number | null }[];
}

export default function SettingsPage() {
  const [defaultLang, setDefaultLang] = useState("English");
  const [defaultMode, setDefaultMode] = useState("standard");
  const [saved, setSaved] = useState(false);

  const { data: health } = useQuery({
    queryKey: ["settings-health"],
    queryFn: () => apiFetch<HealthResp>("/api/v1/system/health"),
  });

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    localStorage.setItem("cp_pref_lang", defaultLang);
    localStorage.setItem("cp_pref_mode", defaultMode);
    setSaved(true);
  };

  return (
    <AppShell>
      <div className="max-w-3xl space-y-6">
        <h1 className="text-2xl font-bold tracking-tight">Settings & Cloud Connectivity</h1>

        <form onSubmit={handleSave} className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-4">
          <h2 className="font-semibold text-sm">User Preferences</h2>
          <div className="grid md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium mb-1">Default Language</label>
              <select
                value={defaultLang}
                onChange={(e) => setDefaultLang(e.target.value)}
                className="w-full px-3 py-2 rounded-md border border-[var(--border)] bg-[var(--surface)] text-sm"
              >
                <option value="English">English</option>
                <option value="Urdu">Urdu</option>
                <option value="Spanish">Spanish</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Default Generation Mode</label>
              <select
                value={defaultMode}
                onChange={(e) => setDefaultMode(e.target.value)}
                className="w-full px-3 py-2 rounded-md border border-[var(--border)] bg-[var(--surface)] text-sm"
              >
                <option value="quick">Quick</option>
                <option value="standard">Standard</option>
                <option value="advanced">Advanced</option>
              </select>
            </div>
          </div>
          <button type="submit" className="px-4 py-2 rounded-md bg-indigo-600 text-white text-xs font-medium">
            Save Preferences
          </button>
          {saved && <span className="ml-3 text-xs text-emerald-600">Preferences saved locally.</span>}
        </form>

        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-3">
          <h2 className="font-semibold text-sm">Backend Cloud Services (Secrets Kept Server-Side)</h2>
          <div className="grid md:grid-cols-2 gap-2 text-xs">
            {health?.services.map((s) => (
              <div key={s.service} className="p-3 rounded-lg border border-[var(--border)] flex justify-between">
                <span className="font-medium">{s.service}</span>
                <span className={s.status === "ok" || s.status === "configured" ? "text-emerald-600" : "text-amber-600"}>
                  {s.status} {s.latency_ms !== null ? `(${s.latency_ms} ms)` : ""}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
