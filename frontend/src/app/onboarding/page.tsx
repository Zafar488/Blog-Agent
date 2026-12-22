"use client";

import Link from "next/link";
import { SectionPage } from "@/components/SectionPage";

export default function OnboardingPage() {
  return (
    <SectionPage
      title="Workspace Onboarding"
      description="Configure your brand voice, AI provider keys, and first article."
    >
      <div className="flex gap-3">
        <Link href="/brands" className="px-4 py-2 rounded-md border border-[var(--border)] text-sm">
          1. Configure Brand Voice
        </Link>
        <Link href="/generator" className="px-4 py-2 rounded-md bg-indigo-600 text-white text-sm">
          2. Generate First Article
        </Link>
      </div>
    </SectionPage>
  );
}
