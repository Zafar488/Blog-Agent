"use client";

import React, { useMemo, useState } from "react";
import { EditorContent, useEditor } from "@tiptap/react";
import { apiFetch } from "@/lib/api";
import StarterKit from "@tiptap/starter-kit";

interface TipTapEditorProps {
  articleId: string;
  initialContent: string;
  onChange: (text: string) => void;
}

const AI_ACTIONS = [
  "Rewrite",
  "Expand",
  "Summarize",
  "Simplify",
  "Improve grammar",
  "Change tone",
  "Verify facts",
  "Regenerate paragraph",
] as const;

export function TipTapEditor({ articleId, initialContent, onChange }: TipTapEditorProps) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [aiPreview, setAiPreview] = useState<{ from: number; to: number; action: string; original: string; suggested: string } | null>(null);

  const editor = useEditor({
    extensions: [StarterKit],
    content: { type: "doc", content: initialContent.split(/\r?\n/).map(text => ({ type: "paragraph", content: text ? [{ type: "text", text }] : [] })) },
    immediatelyRender: false,
    onUpdate: ({ editor: ed }) => {
      onChange(ed.getText({ blockSeparator: "\n" }));
    },
  });

  const stats = useMemo(() => {
    const text = editor?.getText() || initialContent || "";
    const words = text.trim() ? text.trim().split(/\s+/).length : 0;
    const readingMin = Math.max(1, Math.ceil(words / 220));
    return { words, readingMin };
  }, [editor, initialContent]);

  const handleAiAction = async (action: string) => {
    if (!editor || busy) return;
    const { from, to } = editor.state.selection;
    const original = editor.state.doc.textBetween(from, to, " ");
    setAiPreview(null);
    if (!original.trim()) return setError("Select a passage first.");
    if (action === "Verify facts") return setError("Open Quality and choose Retry Verification to check the article against its sources.");
    setBusy(true);
    setError("");
    try {
      const result = await apiFetch<{ suggested: string }>(`/api/v1/articles/${articleId}/revision`, {
        method: "POST", body: JSON.stringify({ action, selection: original }),
      });
      setAiPreview({ from, to, original, action, suggested: result.suggested });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Revision failed");
    } finally {
      setBusy(false);
    }
  };

  const applyPreview = () => {
    if (!editor || !aiPreview) return;
    const { from, to, original, suggested } = aiPreview;
    if (to > editor.state.doc.content.size || editor.state.doc.textBetween(from, to, " ") !== original) {
      setError("The passage changed. Select it again.");
    } else {
      editor.view.dispatch(editor.state.tr.insertText(suggested, from, to));
    }
    setAiPreview(null);
  };

  return (
    <div className="space-y-3">
      <div className="border border-[var(--border)] rounded-lg bg-[var(--surface)] overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2 border-b border-[var(--border)] text-xs text-[var(--muted)]">
          <div className="flex flex-wrap items-center gap-1.5">
            <button type="button" onClick={() => editor?.chain().focus().toggleBold().run()} className="px-2 py-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800 font-semibold">
              B
            </button>
            <button type="button" onClick={() => editor?.chain().focus().toggleItalic().run()} className="px-2 py-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800 italic">
              I
            </button>
            <button type="button" onClick={() => editor?.chain().focus().toggleHeading({ level: 2 }).run()} className="px-2 py-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
              H2
            </button>
            <button type="button" onClick={() => editor?.chain().focus().toggleBulletList().run()} className="px-2 py-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
              List
            </button>
            <button type="button" onClick={() => editor?.chain().focus().toggleCodeBlock().run()} className="px-2 py-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
              Code
            </button>
            <button type="button" onClick={() => editor?.chain().focus().toggleBlockquote().run()} className="px-2 py-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
              Quote
            </button>
            <button type="button" onClick={() => editor?.chain().focus().undo().run()} className="px-2 py-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
              Undo
            </button>
            <button type="button" onClick={() => editor?.chain().focus().redo().run()} className="px-2 py-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
              Redo
            </button>
          </div>
          <span>
            {stats.words} words · {stats.readingMin} min read
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 px-4 py-1.5 border-b border-[var(--border)] bg-slate-50/50 dark:bg-slate-900/30">
          <span className="text-[11px] font-medium text-[var(--muted)] mr-1">AI Selection:</span>
          {AI_ACTIONS.map((act) => (
            <button
              disabled={busy}
              key={act}
              type="button"
              onClick={() => handleAiAction(act)}
              className="px-2 py-0.5 rounded border border-[var(--border)] text-[11px] hover:border-[#4F46E5]"
            >
              {act}
            </button>
          ))}
        </div>

        <EditorContent editor={editor} className="prose dark:prose-invert max-w-none p-4 min-h-[360px] focus:outline-none" />
      </div>

      {busy && <p role="status">Preparing revision...</p>}
      {error && <p role="alert">{error}</p>}
      {aiPreview && (
        <div className="p-4 rounded-lg border border-[#4F46E5] bg-[var(--surface)] space-y-2 text-xs">
          <div className="font-semibold">Revision Preview ({aiPreview.action})</div>
          <div className="text-[var(--muted)]">Original: {aiPreview.original}</div>
          <div className="text-emerald-600">Proposed: {aiPreview.suggested}</div>
          <div className="flex gap-2 pt-1">
            <button type="button" onClick={applyPreview} className="px-3 py-1 rounded bg-[#4F46E5] text-white">
              Apply
            </button>
            <button type="button" onClick={() => setAiPreview(null)} className="px-3 py-1 rounded border border-[var(--border)]">
              Discard
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
