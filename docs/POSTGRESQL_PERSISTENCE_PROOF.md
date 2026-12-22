# Persistence evidence

BLOCKED for PostgreSQL. Two DATABASE_URL entries were present. Both failed SELECT 1. The effective entry failed DNS resolution. The environment file was left unchanged. No cloud schema writes were attempted.

PASS - LIVE VERIFIED for Supabase Storage. A unique object was uploaded (200), downloaded via signed URL, byte compared and removed (200).

PASS - AUTOMATED TEST VERIFIED for SQLite. audit_local.db retained article versions 1 and 2 with 10121 and 10180 characters across server restarts. The original draft is in acceptance-article.md. Version 2 contains the browser edit marker.
