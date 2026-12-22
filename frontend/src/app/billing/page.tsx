"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { SectionPage } from "@/components/SectionPage";
import { apiFetch, getWorkspaceId } from "@/lib/api";

interface BillingSummary {
  plan_tier: string;
  status: string;
  period: string;
  limits: Record<string, number>;
  usage: Record<string, number>;
}

export default function BillingPage() {
  const wsId = getWorkspaceId();
  const { data } = useQuery({
    queryKey: ["billing", wsId],
    queryFn: () => apiFetch<BillingSummary>(`/api/v1/workspaces/${wsId}/billing/summary`),
    enabled: Boolean(wsId),
  });

  return (
    <SectionPage
      title="Billing & Subscriptions"
      description="Manage workspace plan tier, monthly quotas, and usage metering."
    >
      {data ? (
        <div className="space-y-2 text-sm">
          <div>
            <strong>Plan:</strong> {data.plan_tier.toUpperCase()} ({data.status}) · Period: {data.period}
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 pt-2">
            {Object.entries(data.usage).map(([k, v]) => (
              <div key={k} className="p-3 rounded-lg border border-[var(--border)]">
                <div className="text-xs text-[var(--muted)]">{k}</div>
                <div className="font-semibold">
                  {v} / {data.limits[k] ?? "∞"}
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <p className="text-sm text-[var(--muted)]">Sign in to view billing and quota details.</p>
      )}
    </SectionPage>
  );
}
