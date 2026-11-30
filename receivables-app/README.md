# Receivables Resolution Desk — working application foundation

## Included
- Public registration and sign-in with per-workspace data separation.
- PostgreSQL-backed users, workspaces, invoices and activity history.
- Password hashing with scrypt; signed, HTTP-only session cookie; same-site cookie; CSRF double-submit check; baseline security headers.
- Invoice create/update, search, CSV import and activity log.
- Rule-based blocker suggestions from invoice notes.
- Tenant scoping on invoice and activity queries.

## Deployment
Set DATABASE_URL and SECRET_KEY on the host. Build: pip install -r receivables-app/requirements.txt. Start: cd receivables-app && uvicorn main:app --host 0.0.0.0 --port $PORT.

## Security and product boundaries
This is an early-access foundation, not a completed enterprise production system. No document upload is enabled (malware scanning is not yet integrated); no AI model provider is connected (blocker suggestions are deterministic rules); no outbound email/WhatsApp, accounting integrations, MFA, invitation/role management, automated backups/restore verification, independent penetration test, or formal legal/privacy package is included. Do not use highly sensitive client documents until those controls and contractual terms are completed. CSV import is limited to 1 MB. HTTPS is expected at the host. Set a long random SECRET_KEY and a restricted DATABASE_URL.
