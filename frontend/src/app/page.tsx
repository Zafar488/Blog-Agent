import Link from "next/link";
import { ArrowRight, CheckCircle2, ShieldCheck, Sparkles } from "lucide-react";

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <header className="border-b border-[var(--border)] bg-[var(--surface)]">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <span className="font-semibold text-lg tracking-tight">ContentPulse AI</span>
          <div className="flex items-center gap-4 text-sm">
            <Link href="/login" className="text-[var(--muted)] hover:text-[var(--text)]">
              Sign in
            </Link>
            <Link
              href="/register"
              className="px-4 py-2 rounded-md bg-indigo-600 text-white font-medium hover:bg-indigo-700"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-6 py-20">
        <div className="max-w-3xl space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-50 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-300 text-xs font-medium">
            <Sparkles className="h-3.5 w-3.5" />
            Enterprise AI Content Intelligence & Publishing
          </div>
          <h1 className="text-4xl md:text-5xl font-bold tracking-tight leading-tight">
            Research, verify, edit, and publish technical content with confidence.
          </h1>
          <p className="text-lg text-[var(--muted)]">
            A multi-agent LangGraph editorial platform with isolated workspaces, source-grounded fact
            verification, TipTap collaborative editing, and approval-gated CMS publishing.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-2 px-5 py-3 rounded-md bg-indigo-600 text-white font-medium hover:bg-indigo-700"
            >
              Open Workspace <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/generator"
              className="inline-flex items-center gap-2 px-5 py-3 rounded-md border border-[var(--border)] bg-[var(--surface)] font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
            >
              Launch AI Generator
            </Link>
          </div>
        </div>

        <div className="grid md:grid-cols-3 gap-6 mt-16">
          {[
            {
              icon: ShieldCheck,
              title: "Fact-Grounded & Audited",
              desc: "Every external claim is mapped to retrieved evidence URLs with automated fabricated-citation rejection.",
            },
            {
              icon: Sparkles,
              title: "Idempotent Multi-Agent Runs",
              desc: "Durable LangGraph execution with SSE progress, cost caps, and zero duplicate paid API calls.",
            },
            {
              icon: CheckCircle2,
              title: "Workspace Isolation & RBAC",
              desc: "Strict tenant isolation across database records, knowledge bases, and generated media assets.",
            },
          ].map((f) => {
            const Icon = f.icon;
            return (
              <div
                key={f.title}
                className="p-6 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-2"
              >
                <Icon className="h-5 w-5 text-indigo-600" />
                <h2 className="font-semibold text-base">{f.title}</h2>
                <p className="text-sm text-[var(--muted)]">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </main>
    </div>
  );
}
