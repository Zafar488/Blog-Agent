# Database Schema (`docs/DATABASE_SCHEMA.md`)

All tables use UUID (`String(36)`) primary keys, `created_at` / `updated_at` UTC timestamps, foreign key constraints, and `workspace_id` tenant scoping.

- **Identity & Workspaces** (`backend/app/models/user.py`): `profiles`, `workspaces`, `workspace_members` (unique `(workspace_id, user_id)`), `invitations`, `api_keys`.
- **Content & Collaboration** (`backend/app/models/content.py`): `projects`, `articles` (unique `(workspace_id, slug)`, `optimistic_lock_version`), `article_versions` (unique `(article_id, version_number)`), `article_sections`, `comments`, `approvals`.
- **Workflow & Quality** (`backend/app/models/workflow.py`): `generation_jobs` (unique `(workspace_id, idempotency_key)`), `workflow_events`, `research_sources`, `evidence_passages`, `factual_claims`, `claim_evidence`, `keywords`, `seo_reports`, `quality_reports`.
- **Intelligence & Assets** (`backend/app/models/intelligence.py`): `brand_profiles`, `knowledge_documents`, `document_chunks`, `media_assets`.
- **Calendar & Publishing** (`backend/app/models/publishing.py`): `content_calendar`, `publishing_connections` (Fernet-encrypted credentials), `publishing_jobs` (unique `idempotency_key`).
- **Billing & Governance** (`backend/app/models/billing.py`): `subscriptions`, `stripe_webhook_events` (unique `event_id`), `usage_records`, `provider_costs`, `notifications`, `audit_logs`.
