"use client";

import React, { useState } from "react";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { DownloadPdfButton } from "@/components/DownloadPdfButton";
import { AppShell } from "@/components/AppShell";
import { TipTapEditor } from "@/components/TipTapEditor";
import { API_BASE, apiFetch, getToken } from "@/lib/api";

interface ArticleDetail {
  id: string;
  title: string;
  status: string;
  word_count: number;
  markdown_content: string;
  versions: { id: string; version_number: number; created_at: string }[];
}

export default function ArticleEditorPage() {
  const params = useParams<{ id: string }>();
  const [draft, setDraft] = useState<string | null>(null);
  const [mode, setMode] = useState<"rich" | "markdown">("rich");
  const [fullscreen, setFullscreen] = useState(false);
  const [saveMsg, setSaveMsg] = useState("");

  const { data, refetch } = useQuery({
    queryKey: ["article", params.id],
    queryFn: () => apiFetch<ArticleDetail>(`/api/v1/articles/${params.id}`),
    enabled: Boolean(params.id),
  });

  const handleSave = async () => {
    if (!data) return;
    setSaveMsg("");
    try {
      await apiFetch(`/api/v1/articles/${data.id}`, {
        method: "PATCH",
        body: JSON.stringify({ markdown_content: draft ?? data.markdown_content }),
      });
      setSaveMsg("Saved new version");
      refetch();
    } catch (err) {
      setSaveMsg(err instanceof Error ? err.message : "Save failed");
    }
  };

  const downloadExport = async (fmt: string) => {
    const token = getToken();
    const res = await fetch(`${API_BASE}/api/v1/articles/${params.id}/export/${fmt}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error(`Export failed (HTTP ${res.status})`);
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `article.${fmt === "markdown" ? "md" : fmt}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const content = (
    <div className={`space-y-4 ${fullscreen ? "fixed inset-0 z-50 bg-[var(--bg)] p-6 overflow-y-auto" : ""}`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">{data?.title || "Article Editor"}</h1>
          <p className="text-xs text-[var(--muted)]">
            Status: {data?.status || "—"} · {data?.word_count ?? 0} words · Versions: {data?.versions?.length ?? 1}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setMode(mode === "rich" ? "markdown" : "rich")}
            className="px-3 py-2 rounded-md border border-[var(--border)] text-xs"
          >
            {mode === "rich" ? "Markdown Mode" : "Rich Text Mode"}
          </button>
          <button
            onClick={() => setFullscreen(!fullscreen)}
            className="px-3 py-2 rounded-md border border-[var(--border)] text-xs"
          >
            {fullscreen ? "Exit Fullscreen" : "Fullscreen"}
          </button>
          <button
            onClick={handleSave}
            className="px-4 py-2 rounded-md bg-indigo-600 text-white text-xs font-medium"
          >
            Save Version
          </button>
          {data && <DownloadPdfButton articleId={data.id} title={data.title} disabled={["incomplete", "generating", "failed"].includes(data.status)} />}
          {["markdown", "html", "docx", "zip"].map((fmt) => (
            <button
              key={fmt}
              onClick={() => downloadExport(fmt).catch(() => setSaveMsg("Export failed. Please retry."))}
              className="px-2.5 py-2 rounded-md border border-[var(--border)] text-xs uppercase"
            >
              {fmt}
            </button>
          ))}
        </div>
      </div>

      {saveMsg && <div className="text-xs text-emerald-600">{saveMsg}</div>}

      {data && mode === "rich" && (
        <TipTapEditor key={data.id} articleId={data.id} initialContent={draft ?? data.markdown_content} onChange={(val) => setDraft(val)} />
      )}
      {data && mode === "markdown" && (
        <textarea
          rows={18}
          value={draft ?? data.markdown_content}
          onChange={(e) => setDraft(e.target.value)}
          className="w-full p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] font-mono text-sm"
        />
      )}
    </div>
  );

  return fullscreen ? content : <AppShell>{content}</AppShell>;
}
