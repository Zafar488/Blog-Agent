"use client";

import React, { useState } from "react";
import { Bar, BarChart, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AppShell } from "@/components/AppShell";
import { apiFetch, useHasToken } from "@/lib/api";
import { useUIStore } from "@/stores/uiStore";

interface BenchmarkResult {
  kind: string;
  tasks_count: number;
  baseline_ms: number;
  comparison_ms: number;
  measured_speedup_x: number;
  throughput_rps: number;
}

const EXPERIMENTS = [
  { id: "single_vs_multi_agent", label: "Experiment 1: One worker vs four workers" },
  { id: "sequential_vs_parallel", label: "Experiment 2: Sequential vs Parallel Processing" },
  { id: "cached_vs_uncached", label: "Experiment 3: Synthetic work vs warm Redis reads" },
  { id: "normal_vs_recovery", label: "Experiment 4: Normal Execution vs Failure Recovery" },
  { id: "concurrent_requests", label: "Experiment 5: Serial vs concurrent tasks" },
];

export default function BenchmarksPage() {
  const hasToken = useHasToken();
  const pushToast = useUIStore((s) => s.pushToast);
  const [selectedExp, setSelectedExp] = useState(EXPERIMENTS[1].id);
  const [results, setResults] = useState<BenchmarkResult[]>([]);
  const [running, setRunning] = useState(false);

  const handleRun = async () => {
    if (!confirm("Run controlled benchmark experiment? This executes real timing measurements on the backend.")) {
      return;
    }
    setRunning(true);
    try {
      const res = await apiFetch<{
        kind: string;
        tasks_count: number;
        baseline_ms: number;
        comparison_ms: number;
        measured_speedup_x: number;
      }>("/api/v1/benchmarks/run", {
        method: "POST",
        body: JSON.stringify({ kind: selectedExp }),
      });
      const elapsedSec = Math.max(res.comparison_ms / 1000, 0.001);
      const row: BenchmarkResult = {
        ...res,
        kind: res.kind,
        throughput_rps: Number((res.tasks_count / elapsedSec).toFixed(2)),
      };
      setResults((prev) => [...prev, row]);
      pushToast(`Benchmark ${selectedExp} completed`, "success");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Benchmark failed", "error");
    } finally {
      setRunning(false);
    }
  };

  const exportData = (fmt: "csv" | "json") => {
    const content =
      fmt === "json"
        ? JSON.stringify(results, null, 2)
        : [
            "experiment,tasks_count,baseline_ms,comparison_ms,speedup_x,throughput_rps",
            ...results.map((r) => `${r.kind},${r.tasks_count},${r.baseline_ms},${r.comparison_ms},${r.measured_speedup_x},${r.throughput_rps}`),
          ].join("\n");
    const blob = new Blob([content], { type: fmt === "json" ? "application/json" : "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `contentpulse_benchmarks.${fmt}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Performance Benchmarking</h1>
          <p className="text-sm text-[var(--muted)]">
            Synthetic 30 ms tasks. Speedup divides baseline time by comparison time. Recovery injects one 10 ms failure per task. No AI calls are made.
          </p>
        </div>

        <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] flex flex-wrap items-center gap-3">
          <select
            value={selectedExp}
            onChange={(e) => setSelectedExp(e.target.value)}
            className="px-3 py-2 rounded-md border border-[var(--border)] bg-[var(--surface)] text-sm flex-1 min-w-[260px]"
          >
            {EXPERIMENTS.map((ex) => (
              <option key={ex.id} value={ex.id}>
                {ex.label}
              </option>
            ))}
          </select>
          <button
            onClick={handleRun}
            disabled={running || !hasToken}
            className="px-4 py-2 rounded-md bg-[#4F46E5] text-white text-sm font-medium disabled:opacity-50"
          >
            {running ? "Running..." : "Run Experiment"}
          </button>
          {results.length > 0 && (
            <>
              <button onClick={() => exportData("csv")} className="px-3 py-2 rounded-md border border-[var(--border)] text-xs">
                Export CSV
              </button>
              <button onClick={() => exportData("json")} className="px-3 py-2 rounded-md border border-[var(--border)] text-xs">
                Export JSON
              </button>
            </>
          )}
        </div>

        {results.length > 0 && (
          <>
            <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={results}>
                  <XAxis dataKey="kind" tick={{ fontSize: 11 }} />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="baseline_ms" name="Baseline (ms)" fill="#94A3B8" />
                  <Bar dataKey="comparison_ms" name="Comparison (ms)" fill="#4F46E5" />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="border-b border-[var(--border)] text-[var(--muted)]">
                  <tr>
                    <th className="p-3">Experiment</th>
                    <th className="p-3">Tasks</th>
                    <th className="p-3">Baseline (ms)</th>
                    <th className="p-3">Comparison (ms)</th>
                    <th className="p-3">Speedup</th>
                    <th className="p-3">Throughput (tasks/s)</th>
                  </tr>
                </thead>
                <tbody>
                  {results.map((r, i) => (
                    <tr key={i} className="border-b border-[var(--border)] last:border-0">
                      <td className="p-3 font-medium">{r.kind}</td>
                      <td className="p-3">{r.tasks_count}</td>
                      <td className="p-3">{r.baseline_ms}</td>
                      <td className="p-3">{r.comparison_ms}</td>
                      <td className="p-3 font-semibold text-[#10B981]">{r.measured_speedup_x}x</td>
                      <td className="p-3">{r.throughput_rps}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
