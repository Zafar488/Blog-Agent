"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { apiFetch, useHasToken } from "@/lib/api";

interface DashboardData {
  total_articles: number;
  successful_generations: number;
  active_jobs: number;
  average_generation_seconds: number;
  total_tokens: number;
  redis_hit_ratio: number;
  average_quality_score: number | null;
  recent_articles: {
    id: string;
    title: string;
    status: string;
    quality_score: number | null;
    updated_at: string;
  }[];
}

interface HealthData {
  status: string;
  services: { service: string; configured: boolean; status: string; latency_ms: number | null }[];
}

export default function DashboardPage() {
  const hasToken = useHasToken();
  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => apiFetch<DashboardData>("/api/v1/dashboard"),
    enabled: hasToken,
  });

  const { data: health } = useQuery({
    queryKey: ["system-health"],
    queryFn: () => apiFetch<HealthData>("/api/v1/system/health"),
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Dashboard</h1>
            <p className="text-sm text-[var(--muted)]">
              Cloud-Based Multi-Agent AI Blogging System — Live Operational Overview
            </p>
          </div>
          <Link
            href="/generator"
            className="px-4 py-2 rounded-md bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
          >
            + Generate Article
          </Link>
        </div>

        {!hasToken && (
          <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-sm">
            Please <Link href="/login" className="underline text-indigo-600">sign in</Link> or{" "}
            <Link href="/register" className="underline text-indigo-600">register</Link> to view your workspace metrics.
          </div>
        )}

        {isLoading && <div className="text-sm text-[var(--muted)]">Loading dashboard metrics...</div>}
        {error && <div className="text-sm text-red-600">{(error as Error).message}</div>}

        {data && (
          <>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
                <div className="text-xs text-[var(--muted)]">Total Articles</div>
                <div className="text-2xl font-bold mt-1">{data.total_articles}</div>
              </div>
              <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
                <div className="text-xs text-[var(--muted)]">Successful Generations</div>
                <div className="text-2xl font-bold mt-1">{data.successful_generations}</div>
              </div>
              <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
                <div className="text-xs text-[var(--muted)]">Avg Generation Time</div>
                <div className="text-2xl font-bold mt-1">{data.average_generation_seconds}s</div>
              </div>
              <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
                <div className="text-xs text-[var(--muted)]">Total Tokens / Cache Hit</div>
                <div className="text-2xl font-bold mt-1">
                  {data.total_tokens} · {(data.redis_hit_ratio * 100).toFixed(0)}%
                </div>
              </div>
            </div>

            <div className="grid md:grid-cols-2 gap-6">
              <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-3">
                <h2 className="font-semibold text-sm">Recent Articles</h2>
                {data.recent_articles.length === 0 ? (
                  <p className="text-sm text-[var(--muted)]">No articles generated yet.</p>
                ) : (
                  <ul className="space-y-2">
                    {data.recent_articles.map((a) => (
                      <li key={a.id} className="flex items-center justify-between text-sm border-b border-[var(--border)] pb-2">
                        <Link href={`/articles/${a.id}`} className="font-medium hover:underline truncate max-w-[240px]">
                          {a.title}
                        </Link>
                        <span className="text-xs text-[var(--muted)]">
                          {a.status} {a.quality_score !== null ? `· ${a.quality_score}/100` : ""}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-3">
                <h2 className="font-semibold text-sm">Cloud Services Status</h2>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  {health?.services.map((s) => (
                    <div key={s.service} className="p-2.5 rounded-lg border border-[var(--border)] flex items-center justify-between">
                      <span className="font-medium">{s.service}</span>
                      <span className={s.status === "ok" || s.status === "configured" ? "text-emerald-600" : "text-amber-600"}>
                        {s.status}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
