# Generation correctness repair

## Historical incident

Job `d45cae91-4d9c-4d40-a745-1fbee116eb28` and article `bbe45f4b-fd49-451c-be65-141d102514a6` were examined read-only in `audit_local.db`.

| Section | Groq input tokens | Groq completion tokens | Total | Pre-merge words |
|---|---:|---:|---:|---:|
| 1 | 1008 | 657 | 1665 | 285 |
| 2 | 1011 | 1024 | 2035 | 0 |
| 3 | 1003 | 1024 | 2027 | 0 |
| 4 | 997 | 679 | 1676 | 297 |
| 5 | 996 | 536 | 1532 | 285 |

All five records used GPT-OSS 20B and were live cache misses. Sections 2 and 3 had zero retries. The old writer computed the word count directly from the response adapter's `message.content` before Markdown handling, graph reduction, storage or rendering. It unconditionally emitted Completed and appended the stripped value. Both empty outputs hit the exact 1,024-token completion cap. Completion exhaustion is the leading explanation. Finish reason, content and provider reasoning token details were not stored, so the exact provider finish reason cannot be recovered.

The fact-check row contains the saved 429 exception for a retry window beyond the request budget. Its one reported item was a review placeholder. The editor kept a 969-whitespace-token draft and reported length adjustment unavailable. Its event lacks the exception for the second call. An exact provider error for that call cannot be established from the saved record.

The historical total was 15,216 tokens. The 867 writer whitespace tokens, 969 editor whitespace tokens and 1,016 final Markdown whitespace tokens represent different stages. The last count includes visual markup. Canonical final prose is 944 words. For comparison, the separate job `d0043509-3aea-4514-9dd6-4de22ea48882` has 1,166 canonical prose words in its original 1,237-whitespace-token version and 1,170 canonical prose words in the edited version.

## Repair

The writer validates every response and records content presence, normalized finish reason, reported usage and failure details. The assembly gate requires one usable output per planned ID in plan order. Recovery retries only the failed IDs within a bounded attempt count and estimated writer allowance. An incomplete run persists the approved outline, evidence and good sections. Retrying the same job resumes from that checkpoint and preserves the partial article version when the complete article is saved. Historical runs predate the checkpoint and cannot replay their exact outline and accepted pre-editor section text.

Groq requests use max_completion_tokens with low reasoning effort and reasoning excluded from the response on GPT-OSS. Two live smoke calls for the exact missing section titles returned stop, with 291 and 218 prose words respectively. This verifies the provider response path independently of an article rewrite. See [Groq reasoning configuration](https://console.groq.com/docs/reasoning).

The editor rejects revisions that remove required headings, leave thin section bodies, or drop existing links or fenced code. Fact checking uses the final edited prose, separates URL membership from semantic review and requires evidence excerpts to accompany positive support or contradiction. Sentence extraction is heuristic and bounded. A failed provider leaves candidate claims requiring review.

The Generator reads backend prose counts and renders the product-generated linear flowchart. General Mermaid syntax still uses a collapsed source disclosure. Figure source, fenced code, headings, metadata and references are excluded from prose metrics. The editor and quality rubric enforce the same configurable tolerance.

## Scope of verification

The incident data was preserved. Live Gemini success, whole-document factual accuracy, arbitrary language detection, general Mermaid rendering and a durable recovery mechanism for abrupt worker termination remain unverified.

## Regression evidence

- The regression suite passed 39 tests. The API fixture saves an incomplete job, blocks export, retries with the checkpoint, preserves the partial version and rejects a second retry after success. The graph fixture exhausts retries for one writer, then resumes just that section.
- TypeScript, three Vitest tests and the Next.js production build passed. ESLint remains unavailable in this workspace.
- Headless Chrome replayed the historical SQLite events and content through mocked read endpoints. The Generator displayed five planned, three validated, two failed, 944 words and a rendered flowchart.
