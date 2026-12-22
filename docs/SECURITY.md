# Security Architecture (`docs/SECURITY.md`)

- **Authentication**: `bcrypt` password hashing + `HS256` JWT bearer tokens (`backend/app/core/security.py`).
- **Tenant Isolation & RBAC**: Every workspace endpoint enforces `require_workspace_member()` with role hierarchy (`viewer < reviewer < writer < editor < admin < owner`).
- **Storage & Path Traversal**: `IsolatedStorageService` enforces `workspace_id/article_id/version_id/assets` containment and sanitizes all filenames.
- **Credential Encryption**: CMS tokens are encrypted at rest via `cryptography.fernet` (`encrypt_credential`).
- **XSS & Prompt Injection**: HTML exports escape all untrusted text (`html.escape`); Streamlit badges escape dynamic strings; web search results are wrapped in `<untrusted_web_results>` data boundaries.
- **Log Redaction**: `SecretRedactingFilter` masks `gsk_`, `tvly-`, `AIza`, `sk-`, and `Bearer` tokens in logs.
- **Webhooks**: Stripe webhooks verify `Stripe-Signature` HMAC when `STRIPE_WEBHOOK_SECRET` is set and deduplicate via `stripe_webhook_events.event_id`.
