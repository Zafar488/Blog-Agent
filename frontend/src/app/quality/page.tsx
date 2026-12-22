"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AppShell } from "@/components/AppShell";
import { apiFetch, useHasToken } from "@/lib/api";

interface ArticleListResp {
  items: { id: string; title: string }[];
}

interface QualityResp {
  report: {
    total_score: number;
    rubric: {
      label?: string;
      breakdown?: Record<string, number>;
      dimensions?: {
        editorial_quality?: number;
        factual_verification_coverage?: number;
        requested_feature_completion?: {
          word_count_within_tolerance?: boolean;
          requested_words?: number;
          actual_words?: number;
          image_status?: string;
        };
        publication_readiness?: string;
      };
    };
  } | null;
  claims: { id: string; claim_text: string; status: string; explanation: string }[];
}

export default function QualityPage() {
  const hasToken = useHasToken();
  const [selectedId, setSelectedId] = useState("");
  const [retrying, setRetrying] = useState(false);
  const [retryMsg, setRetryMsg] = useState("");

  const { data: articles } = useQuery({
    queryKey: ["articles-for-quality"],
    queryFn: () => apiFetch<ArticleListResp>("/api/v1/articles"),
    enabled: hasToken,
  });

  const activeId = selectedId || articles?.items?.[0]?.id || "";
  const { data, refetch } = useQuery({
    queryKey: ["quality", activeId],
    queryFn: () => apiFetch<QualityResp>(`/api/v1/quality/${activeId}`),
    enabled: Boolean(hasToken && activeId),
  });

  const handleRetryVerification = async () => {
    if (!activeId) return;
    setRetrying(true);
    setRetryMsg("");
    try {
      const res = await apiFetch<{ retried: boolean; claims_verified?: number; reason?: string }>(
        `/api/v1/articles/${activeId}/verify/retry`,
        { method: "POST" }
      );
      setRetryMsg(res.retried ? `Re-verified ${res.claims_verified} claims.` : res.reason || "Skipped");
      refetch();
    } catch (err) {
      setRetryMsg(err instanceof Error ? err.message : "Retry failed");
    } finally {
      setRetrying(false);
    }
  };

  const chartData = Object.entries(data?.report?.rubric?.breakdown || {}).map(([name, score]) => ({
    name,
    score,
  }));
  const dims = data?.report?.rubric?.dimensions;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-bold tracking-tight">SEO & Quality Reports</h1>
          <div className="flex items-center gap-2">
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
            <button
              onClick={handleRetryVerification}
              disabled={!activeId || retrying}
              className="px-3 py-2 rounded-md bg-[#4F46E5] text-white text-xs font-medium disabled:opacity-50"
            >
              {retrying ? "Verifying..." : "Retry Verification"}
            </button>
          </div>
        </div>

        {retryMsg && <div className="text-xs text-[#4F46E5]">{retryMsg}</div>}

        {!data?.report ? (
          <p className="text-sm text-[var(--muted)]">No quality report available for this article yet.</p>
        ) : (
          <>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
                <div className="text-xs text-[var(--muted)]">Editorial Quality</div>
                <div className="text-2xl font-bold mt-1">{data.report.total_score} / 100</div>
              </div>
              <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
                <div className="text-xs text-[var(--muted)]">Verification Coverage</div>
                <div className="text-2xl font-bold mt-1">
                  {((dims?.factual_verification_coverage ?? 0) * 100).toFixed(0)}%
                </div>
              </div>
              <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
                <div className="text-xs text-[var(--muted)]">Word Compliance</div>
                <div className="text-lg font-bold mt-1">
                  {dims?.requested_feature_completion?.actual_words ?? "—"} /{" "}
                  {dims?.requested_feature_completion?.requested_words ?? "—"}
                </div>
              </div>
              <div className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
                <div className="text-xs text-[var(--muted)]">Publication Readiness</div>
                <div className="text-lg font-bold mt-1">{dims?.publication_readiness || "NEEDS_REVIEW"}</div>
              </div>
            </div>

            <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
              <div className="text-xs text-[var(--muted)]">{data.report.rubric.label}</div>
              <div className="h-60 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="score" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-3">
              <h2 className="font-semibold text-sm">Factual Claims Verification</h2>
              {data.claims.length === 0 ? (
                <p className="text-sm text-[var(--muted)]">No citation claims extracted.</p>
              ) : (
                <ul className="space-y-2 text-sm">
                  {data.claims.map((c) => (
                    <li key={c.id} className="border-b border-[var(--border)] pb-2 flex justify-between gap-4">
                      <div>
                        <div>{c.claim_text}</div>
                        <div className="text-xs text-[var(--muted)]">{c.explanation}</div>
                      </div>
                      <span className={c.status.toUpperCase() === "SUPPORTED" ? "text-emerald-600 shrink-0" : "text-amber-600 shrink-0"}>
                        {c.status}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
