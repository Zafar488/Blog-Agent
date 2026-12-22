"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { DownloadPdfButton } from "@/components/DownloadPdfButton";
import { AppShell } from "@/components/AppShell";
import { apiFetch, useHasToken } from "@/lib/api";

interface ArticleListResp {
  total: number;
  items: {
    id: string;
    title: string;
    status: string;
    mode: string;
    word_count: number;
    quality_score: number | null;
    updated_at: string;
  }[];
}

export default function ArticlesPage() {
  const hasToken = useHasToken();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(0);
  const limit = 10;

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["articles-history", search, statusFilter, page],
    queryFn: () =>
      apiFetch<ArticleListResp>(
        `/api/v1/articles?search=${encodeURIComponent(search)}&status_filter=${encodeURIComponent(statusFilter)}&limit=${limit}&offset=${page * limit}`
      ),
    enabled: hasToken,
  });

  const handleDelete = async (id: string, title: string) => {
    if (!confirm(`Delete "${title}"?`)) return;
    await apiFetch(`/api/v1/articles/${id}`, { method: "DELETE" });
    refetch();
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-bold tracking-tight">Article History</h1>
          <Link href="/generator" className="px-4 py-2 rounded-md bg-indigo-600 text-white text-sm font-medium">
            + New Article
          </Link>
        </div>

        <div className="flex flex-wrap gap-3">
          <input
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(0);
            }}
            placeholder="Search articles..."
            className="px-3 py-2 rounded-md border border-[var(--border)] bg-transparent text-sm flex-1 min-w-[200px]"
          />
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(0);
            }}
            className="px-3 py-2 rounded-md border border-[var(--border)] bg-[var(--surface)] text-sm"
          >
            <option value="">All statuses</option>
            <option value="completed">Completed</option>
            <option value="generating">Generating</option>
            <option value="draft">Draft</option>
          </select>
        </div>

        {isLoading && <p className="text-sm text-[var(--muted)]">Loading articles...</p>}
        {data && data.items.length === 0 && (
          <p className="text-sm text-[var(--muted)]">No matching articles found.</p>
        )}

        <div className="grid gap-3">
          {data?.items.map((a) => (
            <div
              key={a.id}
              className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] flex flex-wrap items-center justify-between gap-3"
            >
              <div>
                <Link href={`/articles/${a.id}`} className="font-medium hover:underline">
                  {a.title}
                </Link>
                <div className="text-xs text-[var(--muted)]">
                  {a.word_count} words · Mode: {a.mode} · Status: {a.status}
                  {a.quality_score !== null ? ` · Score: ${a.quality_score}/100` : ""}
                </div>
              </div>
              <div className="flex items-center gap-2">
                {a.word_count > 0 && !["generating", "incomplete", "failed"].includes(a.status) && <DownloadPdfButton articleId={a.id} title={a.title} />}
                <Link
                  href={`/articles/${a.id}`}
                  className="px-3 py-1.5 rounded-md border border-[var(--border)] text-xs"
                >
                  Edit & Export
                </Link>
                <button
                  onClick={() => handleDelete(a.id, a.title)}
                  className="px-3 py-1.5 rounded-md border border-red-200 text-red-600 text-xs"
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>

        {data && data.total > limit && (
          <div className="flex items-center justify-between text-xs text-[var(--muted)]">
            <button disabled={page === 0} onClick={() => setPage((p) => p - 1)} className="px-3 py-1.5 border rounded disabled:opacity-40">
              Previous
            </button>
            <span>
              Page {page + 1} of {Math.ceil(data.total / limit)}
            </span>
            <button
              disabled={(page + 1) * limit >= data.total}
              onClick={() => setPage((p) => p + 1)}
              className="px-3 py-1.5 border rounded disabled:opacity-40"
            >
              Next
            </button>
          </div>
        )}
      </div>
    </AppShell>
  );
}
