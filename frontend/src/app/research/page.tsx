"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { apiFetch, useHasToken } from "@/lib/api";

interface ArticleListResp {
  items: { id: string; title: string }[];
}

interface SourceItem {
  id: string;
  title: string;
  url: string;
  published_at: string | null;
  quality_score: number;
}

export default function ResearchPage() {
  const hasToken = useHasToken();
  const [selectedId, setSelectedId] = useState("");
  const [filter, setFilter] = useState("");

  const { data: articles } = useQuery({
    queryKey: ["articles-for-research"],
    queryFn: () => apiFetch<ArticleListResp>("/api/v1/articles"),
    enabled: hasToken,
  });

  const activeId = selectedId || articles?.items?.[0]?.id || "";
  const { data: sources } = useQuery({
    queryKey: ["research", activeId],
    queryFn: () => apiFetch<SourceItem[]>(`/api/v1/research/${activeId}`),
    enabled: Boolean(hasToken && activeId),
  });

  const filtered = (sources || []).filter(
    (s) => !filter || s.title.toLowerCase().includes(filter.toLowerCase()) || s.url.toLowerCase().includes(filter.toLowerCase())
  );

  return (
    <AppShell>
      <div className="space-y-6">
        <h1 className="text-2xl font-bold tracking-tight">Research Center</h1>

        <div className="flex flex-wrap gap-3">
          <select
            value={activeId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="px-3 py-2 rounded-md border border-[var(--border)] bg-[var(--surface)] text-sm"
          >
            {(articles?.items || []).map((a) => (
              <option key={a.id} value={a.id}>
                {a.title}
              </option>
            ))}
          </select>
          <input
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder="Filter sources by title or URL..."
            className="px-3 py-2 rounded-md border border-[var(--border)] bg-transparent text-sm flex-1 min-w-[200px]"
          />
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] divide-y divide-[var(--border)]">
          {filtered.length === 0 ? (
            <p className="p-4 text-sm text-[var(--muted)]">No research sources found for this article.</p>
          ) : (
            filtered.map((s) => (
              <div key={s.id} className="p-4 flex items-center justify-between gap-4">
                <div className="min-w-0">
                  <a href={s.url} target="_blank" rel="noreferrer" className="font-medium text-sm text-indigo-600 hover:underline block truncate">
                    {s.title}
                  </a>
                  <div className="text-xs text-[var(--muted)] truncate">{s.url}</div>
                </div>
                <div className="text-xs text-[var(--muted)] shrink-0">
                  {s.published_at || "No date"} · Score {s.quality_score}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </AppShell>
  );
}
