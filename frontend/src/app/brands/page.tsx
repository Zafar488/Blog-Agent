"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { SectionPage } from "@/components/SectionPage";
import { apiFetch, getWorkspaceId } from "@/lib/api";

interface BrandProfile {
  id: string;
  name: string;
  tone: string;
  industry: string;
}

export default function BrandsPage() {
  const wsId = getWorkspaceId();
  const { data } = useQuery({
    queryKey: ["brands", wsId],
    queryFn: () => apiFetch<BrandProfile[]>(`/api/v1/workspaces/${wsId}/brand-profiles`),
    enabled: Boolean(wsId),
  });

  return (
    <SectionPage
      title="Brand Voice Profiles"
      description="Manage writing tones, preferred vocabulary, and forbidden terms per workspace."
    >
      {data && data.length > 0 ? (
        <div className="grid gap-3">
          {data.map((b) => (
            <div key={b.id} className="p-3 rounded-lg border border-[var(--border)]">
              <div className="font-medium">{b.name}</div>
              <div className="text-xs text-[var(--muted)]">Tone: {b.tone} · Industry: {b.industry || "General"}</div>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-sm text-[var(--muted)]">No brand profiles configured yet.</p>
      )}
    </SectionPage>
  );
}
