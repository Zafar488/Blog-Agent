"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { DownloadPdfButton } from "@/components/DownloadPdfButton";
import { AppShell } from "@/components/AppShell";
import { API_BASE, apiFetch, getToken, useHasToken } from "@/lib/api";
import { createSSEParser } from "@/lib/sse";

interface AgentLog {
  agent_name: string;
  status: "Pending" | "Running" | "Completed" | "Failed" | "Retrying" | "Skipped" | "Cancelled";
  execution_source?: string;
  provider?: string | null;
  model?: string | null;
  duration_ms?: number;
  input_tokens?: number | null;
  output_tokens?: number | null;
  tokens_used?: number | null;
  cache_hit?: boolean;
  retries?: number;
  section_id?: number | null;
  section_status?: string;
  word_count?: number | null;
  summary?: string;
  error?: string | null;
}

export default function GeneratorPage() {
  const hasToken = useHasToken();
  const [topic, setTopic] = useState("");
  const [audience, setAudience] = useState("Cloud Computing Engineers");
  const [language, setLanguage] = useState("English");
  const [tone, setTone] = useState("Technical");
  const [category, setCategory] = useState("Explainer");
  const [wordCount, setWordCount] = useState(1200);
  const [primaryKeyword, setPrimaryKeyword] = useState("");
  const [secondaryKeywords, setSecondaryKeywords] = useState("");
  const [researchDepth, setResearchDepth] = useState<"light" | "standard" | "deep">("standard");
  const [mode, setMode] = useState<"quick" | "standard" | "advanced">("standard");
  const [enableImages, setEnableImages] = useState(true);
  const [enableSeo, setEnableSeo] = useState(true);
  const [enableFactCheck, setEnableFactCheck] = useState(true);
  const [bypassCache, setBypassCache] = useState(false);
  const [sourceRequirements, setSourceRequirements] = useState("");

  const [jobId, setJobId] = useState<string | null>(null);
  const [articleId, setArticleId] = useState<string | null>(null);
  const [jobStatus, setJobStatus] = useState<string>("idle");
  const [agentLogs, setAgentLogs] = useState<AgentLog[]>([]);
  const [previewWords, setPreviewWords] = useState<number | null>(null);
  const [previewHtml, setPreviewHtml] = useState<string>("");
  const [previewTitle, setPreviewTitle] = useState<string>("");
  const [elapsedSec, setElapsedSec] = useState(0);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const seenSeqRef = useRef<Set<string>>(new Set());
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!submitting) return;
    const t = setInterval(() => setElapsedSec((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [submitting]);

  const loadArticlePreview = useCallback(async (aid: string) => {
    try {
      const art = await apiFetch<{ title: string; preview_html: string; word_count: number }>(`/api/v1/articles/${aid}`);
      setPreviewTitle(art.title);
      setPreviewHtml(art.preview_html || "");
      setPreviewWords(art.word_count);
    } catch {
      // Article may still be generating
    }
  }, []);

  const subscribeToJob = useCallback(
    async (jid: string, aid: string) => {
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      setSubmitting(true);
      setJobStatus("running");

      const token = getToken();
      const parser = createSSEParser((ev) => {
        if (ev.id && seenSeqRef.current.has(ev.id)) return;
        if (ev.id) seenSeqRef.current.add(ev.id);

        try {
          const parsed = JSON.parse(ev.data);
          if (ev.event === "agent_update" && parsed.payload) {
            setAgentLogs((prev) => [...prev, parsed.payload as AgentLog]);
          } else if (ev.event === "status") {
            if (parsed.status) setJobStatus(parsed.status);
            if (parsed.error) setError(parsed.error);
          } else if (ev.event === "job_failed" && parsed.payload?.error) {
            setError(parsed.payload.error);
          }
        } catch {
          // ignore malformed non-JSON frame
        }
      });

      try {
        const res = await fetch(`${API_BASE}/api/v1/jobs/${jid}/events`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
          signal: ctrl.signal,
        });
        if (!res.ok) throw new Error(`SSE stream failed (${res.status})`);
        if (res.body) {
          const reader = res.body.getReader();
          const decoder = new TextDecoder();
          while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            parser.feed(decoder.decode(value, { stream: true }));
          }
          parser.end();
        }
      } catch {
        // Recover from an interrupted stream using the persisted job below.
      }
      try {
        const deadline = Date.now() + 10 * 60_000;
        while (!ctrl.signal.aborted) {
          const job = await apiFetch<{ status: string; error_message?: string | null }>(
            `/api/v1/jobs/${jid}`, { signal: ctrl.signal }
          );
          if (ctrl.signal.aborted) return;
          setJobStatus(job.status);
          if (job.error_message) setError(job.error_message);
          if (!["queued", "running"].includes(job.status)) {
            if ((job.status.startsWith("completed") || job.status === "incomplete")) await loadArticlePreview(aid);
            break;
          }
          if (Date.now() >= deadline) throw new Error("Monitoring timed out. Refresh to check the existing job.");
          await new Promise(resolve => setTimeout(resolve, 3000));
        }
      } catch (err) {
        if (!ctrl.signal.aborted) setError(err instanceof Error ? err.message : "Connection interrupted");
      } finally {
        if (abortRef.current === ctrl) setSubmitting(false);
      }
    },
    [loadArticlePreview]
  );

  // Resume active or completed job after browser refresh without restarting generation
  useEffect(() => {
    let disposed = false;
    const savedJob = localStorage.getItem("cp_last_job_id");
    const savedArt = localStorage.getItem("cp_last_article_id");
    if (savedJob && savedArt && getToken()) {
      setJobId(savedJob);
      setArticleId(savedArt);
      apiFetch<{ job_status?: string; agents: AgentLog[] }>(`/api/v1/agents/status?job_id=${savedJob}`)
        .then((res) => {
          if (disposed || !res.job_status || abortRef.current) return;
          setJobStatus(res.job_status);
          if (res.job_status === "running" || res.job_status === "queued") {
            subscribeToJob(savedJob, savedArt);
          } else {
            setAgentLogs(res.agents || []);
            loadArticlePreview(savedArt);
          }
        })
        .catch(() => {});
    }
    return () => { disposed = true; abortRef.current?.abort(); abortRef.current = null; };
  }, [loadArticlePreview, subscribeToJob]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    setError("");
    setJobId(null);
    setArticleId(null);
    setJobStatus("submitting");
    setAgentLogs([]);
    setPreviewHtml("");
    setPreviewWords(null);
    setPreviewTitle("");
    setElapsedSec(0);
    seenSeqRef.current.clear();
    setSubmitting(true);

    try {
      const idempotencyKey = crypto.randomUUID();
      const job = await apiFetch<{ job_id: string; article_id: string; status: string }>(
        "/api/v1/articles/generate",
        {
          method: "POST",
          body: JSON.stringify({
            topic,
            audience,
            language,
            tone,
            category,
            word_count: wordCount,
            primary_keyword: primaryKeyword,
            secondary_keywords: secondaryKeywords.split(",").map((s) => s.trim()).filter(Boolean),
            research_depth: researchDepth,
            mode,
            enable_images: enableImages,
            enable_seo: enableSeo,
            enable_fact_check: enableFactCheck,
            bypass_cache: bypassCache,
            source_requirements: sourceRequirements,
            idempotency_key: idempotencyKey,
          }),
        }
      );
      setJobId(job.job_id);
      setArticleId(job.article_id);
      localStorage.setItem("cp_last_job_id", job.job_id);
      localStorage.setItem("cp_last_article_id", job.article_id);
      await subscribeToJob(job.job_id, job.article_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start generation");
      setSubmitting(false);
    }
  };

  const handleCancel = async () => {
    if (!jobId) return;
    try {
      const result = await apiFetch<{status: string}>(`/api/v1/jobs/${jobId}/cancel`, { method: "POST" });
      abortRef.current?.abort();
      setJobStatus(result.status);
      setSubmitting(false);
    } catch {
      setError("Cancellation could not be confirmed. Check the monitor.");
    }
  };

  const retryJob = async () => {
    if (!jobId || !articleId || submitting) return;
    setSubmitting(true);
    setError("");
    try {
      await apiFetch(`/api/v1/jobs/${jobId}/retry`, { method: "POST" });
      setAgentLogs([]);
      seenSeqRef.current.clear();
      setElapsedSec(0);
      await subscribeToJob(jobId, articleId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Retry failed");
      setSubmitting(false);
    }
  };

  const currentAgent = agentLogs.at(-1)?.agent_name || "";
  const lastStage = Number(currentAgent.split(".")[0]);
  const articleReady = jobStatus.startsWith("completed");
  const progressLabel = articleReady ? "Article ready"
    : jobStatus === "incomplete" ? "Some sections still need work"
    : jobStatus === "failed" ? "Generation interrupted"
    : jobStatus === "cancelled" ? "Generation cancelled"
    : !submitting ? "Ready to generate"
    : lastStage >= 9 ? "Preparing the PDF"
    : lastStage >= 6 ? "Reviewing the content"
    : lastStage >= 4 ? "Writing article sections"
    : lastStage === 3 ? "Preparing the article outline"
    : "Researching your topic";
  const writerResults = new Map(agentLogs.filter(log => log.section_id != null).map(log => [log.section_id, log]));
  const validatedCount = [...writerResults.values()].filter(log => log.status === "Completed" && (log.word_count || 0) > 0).length;

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI Content Generator</h1>
          <p className="text-sm text-[var(--muted)]">
            Choose your writing preferences, then read, edit, or download the finished article.
          </p>
        </div>

        <div className="grid lg:grid-cols-12 gap-6">
          <form onSubmit={handleGenerate} className="lg:col-span-5 p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-4 h-fit">
            {!hasToken && (
              <div className="p-3 rounded-lg border border-amber-300 bg-amber-50 dark:bg-amber-950/30 text-xs">
                Sign in required: <Link href="/login" className="underline font-medium">Sign in</Link> or{" "}
                <Link href="/register" className="underline font-medium">Register</Link>.
              </div>
            )}
            {error && <div className="p-3 rounded-lg bg-red-50 dark:bg-red-950/30 text-xs text-red-600">{error}</div>}

            <div>
              <label className="block text-xs font-medium mb-1">Topic</label>
              <textarea
                required
                rows={2}
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder="e.g., Federated Learning and Distributed AI in Cloud Computing Environments"
                className="w-full px-3 py-2 rounded-md border border-[var(--border)] bg-transparent text-sm"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium mb-1">Target Audience</label>
                <input value={audience} onChange={(e) => setAudience(e.target.value)} className="w-full px-3 py-1.5 rounded-md border border-[var(--border)] bg-transparent text-xs" />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Language</label>
                <select value={language} onChange={(e) => setLanguage(e.target.value)} className="w-full px-3 py-1.5 rounded-md border border-[var(--border)] bg-[var(--surface)] text-xs">
                  <option value="English">English</option>
                  <option value="Urdu">Urdu</option>
                  <option value="Spanish">Spanish</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Tone</label>
                <select value={tone} onChange={(e) => setTone(e.target.value)} className="w-full px-3 py-1.5 rounded-md border border-[var(--border)] bg-[var(--surface)] text-xs">
                  <option value="Technical">Technical</option>
                  <option value="Academic">Academic</option>
                  <option value="Professional">Professional</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Category</label>
                <select value={category} onChange={(e) => setCategory(e.target.value)} className="w-full px-3 py-1.5 rounded-md border border-[var(--border)] bg-[var(--surface)] text-xs">
                  <option value="System Design">System Design</option>
                  <option value="Explainer">Explainer</option>
                  <option value="Tutorial">Tutorial</option>
                  <option value="Comparison">Comparison</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Word Count</label>
                <input type="number" min={300} max={5000} step={100} value={wordCount} onChange={(e) => setWordCount(Number(e.target.value))} className="w-full px-3 py-1.5 rounded-md border border-[var(--border)] bg-transparent text-xs" />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Research Depth</label>
                <select value={researchDepth} onChange={(e) => setResearchDepth(e.target.value as typeof researchDepth)} className="w-full px-3 py-1.5 rounded-md border border-[var(--border)] bg-[var(--surface)] text-xs">
                  <option value="light">Light</option>
                  <option value="standard">Standard</option>
                  <option value="deep">Deep</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium mb-1">Generation Mode</label>
                <select value={mode} onChange={(e) => setMode(e.target.value as typeof mode)} className="w-full px-3 py-1.5 rounded-md border border-[var(--border)] bg-[var(--surface)] text-xs">
                  <option value="quick">Quick</option>
                  <option value="standard">Standard</option>
                  <option value="advanced">Advanced</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Primary Keyword</label>
                <input value={primaryKeyword} onChange={(e) => setPrimaryKeyword(e.target.value)} placeholder="Optional" className="w-full px-3 py-1.5 rounded-md border border-[var(--border)] bg-transparent text-xs" />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium mb-1">Secondary Keywords</label>
              <input value={secondaryKeywords} onChange={(e) => setSecondaryKeywords(e.target.value)} placeholder="Distributed AI, Edge Computing" className="w-full px-3 py-1.5 rounded-md border border-[var(--border)] bg-transparent text-xs" />
            </div>

            <div>
              <label className="block text-xs font-medium mb-1">Source Requirements</label>
              <input value={sourceRequirements} onChange={(e) => setSourceRequirements(e.target.value)} placeholder="Primary research & official docs" className="w-full px-3 py-1.5 rounded-md border border-[var(--border)] bg-transparent text-xs" />
            </div>

            <div className="grid grid-cols-2 gap-2 text-xs">
              <label className="flex items-center gap-2"><input type="checkbox" checked={enableImages} onChange={(e) => setEnableImages(e.target.checked)} /> Image Generation</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={enableSeo} onChange={(e) => setEnableSeo(e.target.checked)} /> SEO Optimization</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={enableFactCheck} onChange={(e) => setEnableFactCheck(e.target.checked)} /> Fact Verification</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={bypassCache} onChange={(e) => setBypassCache(e.target.checked)} /> Bypass Cache (Cold)</label>
            </div>

            <div className="flex flex-wrap gap-2 pt-2">
              <button type="submit" disabled={submitting || !hasToken} className="px-4 py-2 rounded-md bg-[#4F46E5] text-white text-xs font-medium disabled:opacity-50">
                {submitting ? "Generating..." : "Generate Article"}
              </button>
              {submitting && (
                <button type="button" onClick={handleCancel} className="px-3 py-2 rounded-md border border-[var(--border)] text-xs">
                  Cancel
                </button>
              )}
              {!submitting && ["failed", "cancelled", "timed_out", "incomplete"].includes(jobStatus) && (
                <button type="button" onClick={retryJob} className="px-3 py-2 rounded-md border text-xs">
                  {jobStatus === "incomplete" ? "Retry Missing Sections" : "Retry original job"}
                </button>
              )}
              {jobId && (
                <Link href={`/monitor?jobId=${jobId}`} className="px-3 py-2 rounded-md border border-[var(--border)] text-xs">
                  Open Live Monitor
                </Link>
              )}
              {articleId && (
                <Link href={`/articles/${articleId}`} className="px-3 py-2 rounded-md border border-[var(--border)] text-xs">
                  Open Editor
                </Link>
              )}
            </div>
          </form>

          <div className="lg:col-span-7 space-y-4">
            <section className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-3">
              <h2 role="status" className="text-sm font-semibold">{progressLabel}</h2>
              {submitting && <p className="text-xs text-[var(--muted)]">{elapsedSec}s elapsed</p>}
              {writerResults.size > 0 && <p className="text-xs text-[var(--muted)]">{validatedCount} sections validated</p>}
              {jobStatus === "completed_with_warnings" && (
                <p className="text-xs text-amber-600">The article is saved. Review its facts and editorial notes before publishing.</p>
              )}
              {error && <p role="alert" className="text-xs text-red-600">{error}</p>}
            </section>
            {previewHtml && (
              <section className="p-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs text-[var(--muted)]">{previewWords ?? 0} prose words</span>
                  {articleReady && articleId && <DownloadPdfButton articleId={articleId} title={previewTitle} />}
                </div>
                <article className="article-preview" dir="auto" dangerouslySetInnerHTML={{ __html: previewHtml }} />
              </section>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
