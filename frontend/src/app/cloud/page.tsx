"use client";

import React, { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { Background, Controls, Edge, Node, ReactFlow } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AppShell } from "@/components/AppShell";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { apiFetch, useHasToken } from "@/lib/api";

interface CloudMetrics {
  environment_scope: string;
  database_mode?: string;
  database_dialect?: string;
  is_cloud_postgresql?: boolean;
  uptime_seconds: number;
  cpu_percent: number;
  ram_percent: number;
  ram_used_mb: number;
  database_latency_ms: number | null;
  redis_latency_ms: number | null;
  redis_hit_ratio: number;
  active_jobs: number;
  failed_jobs: number;
  total_tokens: number;
  services: Record<string, { status: string; configured: boolean; latency_ms: number | null }>;
}

export default function CloudMonitoringPage() {
  const hasToken = useHasToken();
  const { data, refetch } = useQuery({
    queryKey: ["cloud-metrics"],
    queryFn: () => apiFetch<CloudMetrics>("/api/v1/cloud/metrics"),
    enabled: hasToken,
    refetchInterval: 5000,
  });

  const { nodes, edges } = useMemo(() => {
    const svc = data?.services || {};
    const colorFor = (name: string) => {
      const st = svc[name]?.status;
      if (st === "ok") return "#dcfce7";
      if (st === "error") return "#fee2e2";
      return "#f1f5f9";
    };

    const n: Node[] = [
      { id: "next", position: { x: 20, y: 90 }, data: { label: "Next.js 15\nFrontend" }, style: { background: "#e0e7ff", borderRadius: 8, fontSize: 11 } },
      { id: "api", position: { x: 190, y: 90 }, data: { label: "FastAPI\nBackend" }, style: { background: "#e0e7ff", borderRadius: 8, fontSize: 11 } },
      { id: "lg", position: { x: 360, y: 90 }, data: { label: "LangGraph\n10 Agents" }, style: { background: "#ede9fe", borderRadius: 8, fontSize: 11 } },
      { id: "groq", position: { x: 540, y: 10 }, data: { label: `Groq LLM\n(${svc.groq?.status || "unknown"})` }, style: { background: colorFor("groq"), borderRadius: 8, fontSize: 11 } },
      { id: "tavily", position: { x: 540, y: 70 }, data: { label: `Tavily\n(${svc.tavily?.status || "unknown"})` }, style: { background: colorFor("tavily"), borderRadius: 8, fontSize: 11 } },
      { id: "gemini", position: { x: 540, y: 130 }, data: { label: `Gemini\n(${svc.gemini?.status || "unknown"})` }, style: { background: colorFor("gemini"), borderRadius: 8, fontSize: 11 } },
      { id: "redis", position: { x: 360, y: 200 }, data: { label: `Redis\n(${svc.redis?.status || "unknown"})` }, style: { background: colorFor("redis"), borderRadius: 8, fontSize: 11 } },
      { id: "supa", position: { x: 190, y: 200 }, data: { label: `${data?.database_dialect || "Database"}\n(${svc.postgresql?.status || "unknown"})` }, style: { background: colorFor("postgresql"), borderRadius: 8, fontSize: 11 } },
    ];
    const e: Edge[] = [
      { id: "e1", source: "next", target: "api" },
      { id: "e2", source: "api", target: "lg" },
      { id: "e3", source: "lg", target: "groq" },
      { id: "e4", source: "lg", target: "tavily" },
      { id: "e5", source: "lg", target: "gemini" },
      { id: "e6", source: "api", target: "redis" },
      { id: "e7", source: "api", target: "supa" },
    ];
    return { nodes: n, edges: e };
  }, [data]);

  const latencyChart = [
    { name: `${data?.database_dialect || "Database"} (ms)`, value: data?.database_latency_ms ?? null },
    { name: "Redis (ms)", value: data?.redis_latency_ms ?? null },
  ];

  const envLabel = data?.environment_scope === "container" ? "Docker Container" : "Host";

  return (
    <AppShell>
      <ErrorBoundary>
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold tracking-tight">Cloud Infrastructure Monitor</h1>
              <p className="text-sm text-[var(--muted)]">
                Environment: <strong>{envLabel}</strong> · DB: <strong>{data?.database_dialect || "—"} ({data?.database_mode || "—"})</strong> · Uptime: {data?.uptime_seconds ?? 0}s
              </p>
            </div>
            <button onClick={() => refetch()} className="px-4 py-2 rounded-md border border-[var(--border)] text-sm">
              Refresh
            </button>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
              <div className="text-xs text-[var(--muted)]">CPU Utilization</div>
              <div className="text-2xl font-bold mt-1">{data?.cpu_percent ?? 0}%</div>
            </div>
            <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
              <div className="text-xs text-[var(--muted)]">RAM Utilization</div>
              <div className="text-2xl font-bold mt-1">
                {data?.ram_percent ?? 0}% ({data?.ram_used_mb ?? 0} MB)
              </div>
            </div>
            <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
              <div className="text-xs text-[var(--muted)]">DB / Redis Latency</div>
              <div className="text-2xl font-bold mt-1">
                {data?.database_latency_ms ?? "—"} / {data?.redis_latency_ms ?? "—"} ms
              </div>
            </div>
            <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
              <div className="text-xs text-[var(--muted)]">Cache Hit / Active / Failed</div>
              <div className="text-2xl font-bold mt-1">
                {((data?.redis_hit_ratio ?? 0) * 100).toFixed(0)}% · {data?.active_jobs ?? 0} · {data?.failed_jobs ?? 0}
              </div>
            </div>
          </div>

          <div className="grid md:grid-cols-2 gap-6">
            <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] h-72">
              <h2 className="font-semibold text-sm mb-2">Live Infrastructure Topology</h2>
              <div className="h-56">
                <ReactFlow nodes={nodes} edges={edges} fitView>
                  <Background />
                  <Controls />
                </ReactFlow>
              </div>
            </div>

            <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] h-72">
              <h2 className="font-semibold text-sm mb-2">Database & Cache Latency (ms)</h2>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={latencyChart}>
                    <XAxis dataKey="name" />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="value" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      </ErrorBoundary>
    </AppShell>
  );
}
