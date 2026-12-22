# Local article and PDF verification

## Start the application

From the project root, install dependencies with `python -m pip install -e ".[dev]"` and run `npm.cmd --prefix frontend ci` if the frontend dependencies are missing.

Use two PowerShell terminals. The settings below reproduce the isolated acceptance environment. Omit the DATABASE_URL and STORAGE_ROOT overrides to use the deployment's existing configuration.

```powershell
Set-Location 'E:\ali blog agent'
$env:PYTHONPATH='.;src;backend'
$env:DATABASE_URL='sqlite:///./audit_pdf_acceptance.db'
$env:STORAGE_ROOT='./audit_storage/pdf_acceptance'
$env:CORS_ORIGINS='http://127.0.0.1:3042'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8042
```

```powershell
Set-Location 'E:\ali blog agent\frontend'
$env:NEXT_PUBLIC_API_URL='http://127.0.0.1:8042'
npm.cmd run dev -- -H 127.0.0.1 -p 3042
```

Open http://127.0.0.1:3042/generator.

## Implementation

- ReportLab renders A4 PDFs. Markdown-it provides the existing Markdown article structure for export and preview. Pillow rasterizes the linear Mermaid flowcharts this application generates. Other Mermaid graphs are omitted. PDF figures are loaded from the stored article asset directory.
- Files are prepared automatically for new generated versions and cached under workspace, article and version IDs. An edited version gets a new PDF on the next download. The authenticated export endpoint retries rendering if the file is unavailable.
- The Generator displays simple milestones. Detailed execution stays in Live Agent Studio.
- The Ubuntu container installs a Unicode font. The Windows test used Arial and verified a right-to-left Urdu fixture. The live article was English.

## Live generation

Job `9a9d8a4a-cd75-4712-a6f5-b9ef8954e7db`, article `6ff14894-bed0-4172-90c8-94b99fb762d1`. Generated with the existing Groq and Tavily integrations. Settings were Standard generation and research, Professional tone, English, Explainer, Cloud Engineers and 1,200 requested words.

The saved article contained 1,281 prose words. The five validated writer outputs contained 279, 281, 319, 230 and 172 prose words before assembly and editing. It completed with warnings. Tavily supplied nine sources. Automated verification reported no covered claims after a provider failure and recorded 30 candidates for human review. The image stage used a graphical flowchart. The generation worker automatically saved the first PDF before the download check. The initial browser download found a missing import in filename generation. The same article was retained for the post-fix browser pass.

## Artifacts and checks

The original and edited sample PDFs are under `output/pdf/`. Both have four numbered A4 pages and 13 clickable link annotations. All pages were rasterized and reviewed. The inspection found nonbreaking-hyphen glyph gaps and a split bibliography in the early export. The final printable layout normalizes those characters and keeps the diagram and references together. The edited PDF contains the saved “E2E Verified Section” paragraph.

The full backend suite passed 42 tests. TypeScript and three Vitest tests passed. The live browser journey passed 24 assertions, including all five export formats, persisted edits, and sign-in again. Its first completed pass reported two background 401 responses at logout. The frontend now uses a full navigation at logout to discard stale page requests.

## Files changed

- PDF rendering and Markdown preview in `backend/app/services/article_pdf.py` and `backend/app/services/export.py`.
- Version-scoped PDF generation, article downloads, and older article references in `backend/app/api/v1/cloud_platform.py`.
- Writer instructions, duplicate-paragraph validation, and references in `src/cloud_blog/agents.py` and `src/cloud_blog/content_validation.py`.
- UI and shared PDF control in `frontend/src/app/generator/page.tsx`, `frontend/src/app/articles/page.tsx`, `frontend/src/app/articles/[id]/page.tsx`, `frontend/src/components/DownloadPdfButton.tsx`, `frontend/src/app/globals.css`, `frontend/src/components/AppShell.tsx`, and `frontend/src/lib/api.ts`.
- Verification in `backend/tests/test_article_pdf.py`, `backend/tests/test_cloud_platform_api.py`, and `scripts/browser_e2e.py`. Dependencies and container fonts are declared in `pyproject.toml` and `infrastructure/backend.Dockerfile`.

Live acceptance used isolated SQLite storage. It did not modify existing users or articles. Factual review remains necessary for the generated sample, especially its quantitative examples. The renderer supports the application's linear Mermaid fallback. General Mermaid graphs and arbitrary remote images are outside the verified rendering path.
