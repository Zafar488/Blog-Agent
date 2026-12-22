"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { SectionPage } from "@/components/SectionPage";
import { apiFetch, getWorkspaceId } from "@/lib/api";

interface CalendarItem {
  id: string;
  title: string;
  scheduled_at: string;
  timezone: string;
  status: string;
}

export default function CalendarPage() {
  const wsId = getWorkspaceId();
  const { data } = useQuery({
    queryKey: ["calendar", wsId],
    queryFn: () => apiFetch<CalendarItem[]>(`/api/v1/workspaces/${wsId}/calendar`),
    enabled: Boolean(wsId),
  });

  return (
    <SectionPage
      title="Content Calendar"
      description="Schedule articles across timezones with approval gates and campaign tracking."
    >
      {data && data.length > 0 ? (
        <ul className="space-y-2 text-sm">
          {data.map((i) => (
            <li key={i.id} className="flex justify-between border-b border-[var(--border)] pb-2">
              <span className="font-medium">{i.title}</span>
              <span className="text-[var(--muted)]">
                {new Date(i.scheduled_at).toLocaleString()} ({i.timezone}) · {i.status}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-[var(--muted)]">No scheduled content items yet.</p>
      )}
    </SectionPage>
  );
}
