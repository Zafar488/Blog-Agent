"use client";

import { useState } from "react";
import { API_BASE, getToken } from "@/lib/api";

export function DownloadPdfButton({ articleId, title, disabled = false }: {
  articleId: string;
  title: string;
  disabled?: boolean;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);

  async function download() {
    setBusy(true);
    setError(false);
    try {
      const token = getToken();
      const response = await fetch(`${API_BASE}/api/v1/articles/${encodeURIComponent(articleId)}/export/pdf`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok || !response.headers.get("Content-Type")?.startsWith("application/pdf")) throw new Error();
      const file = await response.blob();
      if (await file.slice(0, 5).text() !== "%PDF-") throw new Error();
      const objectUrl = URL.createObjectURL(file);
      const link = document.createElement("a");
      link.href = objectUrl;
      const serverName = response.headers.get("Content-Disposition")?.match(/filename\*=UTF-8''([^;]+)/i)?.[1];
      link.download = serverName ? decodeURIComponent(serverName) : `${title.replace(/[^\p{L}\p{N}-]+/gu, "_") || "Article"}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <span className="inline-flex flex-col gap-1">
      <button type="button" onClick={download} disabled={disabled || busy}
        className="rounded-md border border-[var(--border)] px-3 py-2 text-xs font-medium disabled:opacity-50">
        {busy ? "Preparing PDF…" : error ? "Retry PDF Generation" : "Download PDF"}
      </button>
      {error && <span role="alert" className="text-xs text-amber-600">The PDF is unavailable. Retry to prepare it again.</span>}
    </span>
  );
}
