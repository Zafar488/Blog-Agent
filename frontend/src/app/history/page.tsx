"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { apiFetch, useHasToken } from "@/lib/api";

interface AgentsStatusResp {
  job_id: string | null;
  job_status?: string;
  agents: {
    agent_name: string;
    status: string;
    section_id?: number;
    word_count?: number;
    duration_ms: number;
    tokens_used: number;
    retries: number;
    summary: string;
  }[];
}

export default function ExecutionHistoryPage() {
  const hasToken = useHasToken();
  const { data, isLoading } = useQuery({
    queryKey: ["execution-history"],
    queryFn: () => apiFetch<AgentsStatusResp>("/api/v1/agents/status"),
    enabled: hasToken,
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Execution History</h1>
            <p className="text-sm text-[var(--muted)]">
              Inspect persisted LangGraph workflow runs and replay in Live Agent Studio.
            </p>
          </div>
          <Link href="/monitor" className="px-4 py-2 rounded-md bg-[#4F46E5] text-white text-xs font-medium">
            Open Live Agent Studio
          </Link>
        </div>

        {isLoading && <p className="text-sm text-[var(--muted)]">Loading execution history...</p>}

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="border-b border-[var(--border)] text-xs text-[var(--muted)]">
              <tr>
                <th className="p-3">Agent</th>
                <th className="p-3">Status</th>
                <th className="p-3">Duration</th>
                <th className="p-3">Tokens</th>
                <th className="p-3">Summary</th>
              </tr>
            </thead>
            <tbody>
              {(data?.agents || []).length === 0 ? (
                <tr>
                  <td colSpan={5} className="p-4 text-center text-[var(--muted)]">
                    No execution history recorded yet.
                  </td>
                </tr>
              ) : (
                data?.agents.map((a, idx) => (
                  <tr key={idx} className="border-b border-[var(--border)] last:border-0">
                    <td className="p-3 font-medium">{a.agent_name}</td>
                    <td className="p-3">{a.section_id != null && a.status === "Completed" && !a.word_count ? "Failed" : a.status}</td>
                    <td className="p-3">{a.duration_ms} ms</td>
                    <td className="p-3">{a.tokens_used}</td>
                    <td className="p-3 text-xs text-[var(--muted)]">{a.summary}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </AppShell>
  );
}
