"use client";

import React, { Suspense, useMemo } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Background, Controls, Edge, MiniMap, Node, ReactFlow } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { AppShell } from "@/components/AppShell";
import { apiFetch, useHasToken } from "@/lib/api";

interface AgentRecord {
  agent_name: string;
  status: string;
  execution_source?: string;
  model?: string | null;
  duration_ms: number;
  input_tokens?: number | null;
  output_tokens?: number | null;
  tokens_used: number | null;
  section_id?: number;
  word_count?: number;
  cache_hit?: boolean;
  retries: number;
  summary: string;
  error?: string | null;
}

interface AgentsStatusResp {
  job_id: string | null;
  job_status?: string;
  agents: AgentRecord[];
}

const TEN_AGENTS = [
  "1. Supervisor",
  "2. Research",
  "3. Content Planner",
  "4. SEO Analyzer",
  "5. Parallel Writer",
  "6. Fact Checker",
  "7. Professional Editor",
  "8. Image Generator",
  "9. Quality Evaluator",
  "10. Export & Storage",
];

const STATUS_STYLE: Record<string, { bg: string; border: string }> = {
  Pending: { bg: "#f1f5f9", border: "#94a3b8" },
  Running: { bg: "#dbeafe", border: "#2563eb" },
  Completed: { bg: "#dcfce7", border: "#16a34a" },
  Failed: { bg: "#fee2e2", border: "#dc2626" },
  Retrying: { bg: "#fef3c7", border: "#d97706" },
  Skipped: { bg: "#e2e8f0", border: "#64748b" },
};

function MonitorInner() {
  const params = useSearchParams();
  const urlJobId = params.get("jobId") || "";
  const hasToken = useHasToken();

  const { data, refetch } = useQuery({
    queryKey: ["agents-status", urlJobId],
    queryFn: () => apiFetch<AgentsStatusResp>(urlJobId ? `/api/v1/agents/status?job_id=${urlJobId}` : "/api/v1/agents/status"),
    enabled: hasToken,
    refetchInterval: 2500,
  });

  const { nodes, edges } = useMemo(() => {
    const statusMap: Record<string, AgentRecord> = {};
    for (const a of data?.agents || []) {
      const key = a.agent_name.startsWith("5. Writer") ? "5. Parallel Writer" : a.agent_name;
      if (key !== "5. Parallel Writer") statusMap[key] = a;
    }
    const writers = Array.from(new Map((data?.agents || []).filter(a => a.section_id != null)
      .map(a => [a.section_id, a])).values());
    const failed = writers.some(a => a.status === "Failed" || (a.status === "Completed" && !a.word_count));
    const planned = Number([...data?.agents || []].reverse().find(a => a.agent_name.startsWith("3."))
      ?.summary.match(/Planned (\d+)/)?.[1] || 0);
    if (writers.length) {
      statusMap["5. Parallel Writer"] = {
        ...writers[0],
        status: failed ? "Failed" : planned === writers.length && writers.every(a => a.status === "Completed")
          ? "Completed" : "Running",
        tokens_used: (data?.agents || []).filter(a => a.section_id != null)
          .reduce((total, a) => total + (a.tokens_used ?? 0), 0),
      };
    }

    const flowNodes: Node[] = TEN_AGENTS.map((name, idx) => {
      const rec = statusMap[name];
      const st = rec?.status || "Pending";
      const colors = STATUS_STYLE[st] || STATUS_STYLE.Pending;
      return {
        id: String(idx + 1),
        position: { x: (idx % 5) * 215, y: Math.floor(idx / 5) * 140 },
        data: { label: `${name}\n(${st} · ${rec?.tokens_used ?? 0} tok)` },
        style: {
          background: colors.bg,
          border: `2px solid ${colors.border}`,
          borderRadius: 8,
          padding: 8,
          fontSize: 11,
          color: "#0f172a",
          width: 185,
        },
      };
    });

    const flowEdges: Edge[] = TEN_AGENTS.slice(0, -1).map((_, idx) => ({
      id: `e${idx + 1}-${idx + 2}`,
      source: String(idx + 1),
      target: String(idx + 2),
      animated: data?.job_status === "running",
    }));

    return { nodes: flowNodes, edges: flowEdges };
  }, [data]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Live Agent Studio</h1>
          <p className="text-sm text-[var(--muted)]">
            Job: {data?.job_id || "Latest"} · Status: {data?.job_status || "—"}
          </p>
        </div>
        <button onClick={() => refetch()} className="px-4 py-2 rounded-md border border-[var(--border)] text-sm">
          Refresh
        </button>
      </div>

      <div className="h-[360px] rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
        <ReactFlow nodes={nodes} edges={edges} fitView>
          <Background />
          <Controls />
          <MiniMap />
        </ReactFlow>
      </div>

      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="border-b border-[var(--border)] text-[var(--muted)]">
            <tr>
              <th className="p-3">Agent</th>
              <th className="p-3">Status</th>
              <th className="p-3">Source</th>
              <th className="p-3">Model</th>
              <th className="p-3">Duration</th>
              <th className="p-3">In / Out / Total</th>
              <th className="p-3">Summary / Error</th>
            </tr>
          </thead>
          <tbody>
            {(data?.agents || []).length === 0 ? (
              <tr>
                <td colSpan={7} className="p-4 text-center text-[var(--muted)]">
                  No agent executions recorded yet. Start a job in AI Generator.
                </td>
              </tr>
            ) : (
              data?.agents.map((a, i) => (
                <tr key={i} className="border-b border-[var(--border)] last:border-0">
                  <td className="p-3 font-medium">{a.agent_name}</td>
                  <td className="p-3">{a.section_id != null && a.status === "Completed" && !a.word_count ? "Failed" : a.status}</td>
                  <td className="p-3">{a.execution_source || "LOCAL"}</td>
                  <td className="p-3">{a.model || "—"}</td>
                  <td className="p-3">{a.duration_ms} ms</td>
                  <td className="p-3">
                    {a.input_tokens ?? "—"} / {a.output_tokens ?? "—"} / {a.tokens_used ?? "—"}
                  </td>
                  <td className="p-3 text-[var(--muted)]">{a.error || a.summary}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function MonitorPage() {
  return (
    <AppShell>
      <Suspense fallback={<div className="text-sm text-[var(--muted)]">Loading monitor...</div>}>
        <MonitorInner />
      </Suspense>
    </AppShell>
  );
}
