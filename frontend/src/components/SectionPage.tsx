"use client";

import React from "react";
import { AppShell } from "@/components/AppShell";

export function SectionPage({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children?: React.ReactNode;
}) {
  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">{title}</h1>
          <p className="text-sm text-[var(--muted)]">{description}</p>
        </div>
        <div className="p-6 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
          {children || (
            <p className="text-sm text-[var(--muted)]">
              Connect your workspace and run an article generation job to populate this view with live data.
            </p>
          )}
        </div>
      </div>
    </AppShell>
  );
}
