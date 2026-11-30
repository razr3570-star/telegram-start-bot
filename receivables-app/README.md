# Receivables Resolution Desk — early-access application

## Working features
- Private workspaces with sign-up/sign-in and tenant-scoped invoice, payment, task and activity data.
- Password hashing (scrypt), signed HTTP-only session cookie, CSRF double-submit protection, security headers, login throttling and workspace write-role checks.
- Invoice register: create, update, search, CSV import/export and rule-based blocker suggestions.
- Invoice intake assistant: local browser-side PDF text extraction and OCR for supported scans/images; detected fields are suggestions and must be reviewed.
- Buyer portfolio: customer-wise invoiced, received and outstanding totals.
- Payment register: allocate partial or full receipts to an invoice; prevent over-allocation.
- Reconciliation: invoice value, receipts allocated and remaining balance.
- Resolution tasks: owner, priority, due date, linked invoice and completion status.
- Activity history and portfolio summary endpoint.
- Automated CI checks for Python syntax, browser JavaScript syntax and core API workflows.

## Deployment
Set DATABASE_URL and a long random SECRET_KEY on the host. Build: pip install -r receivables-app/requirements.txt. Start: cd receivables-app && uvicorn main:app --host 0.0.0.0 --port $PORT.

## File and security boundaries
Invoice files selected in the browser are read locally for extraction; originals are not uploaded or retained. Server-side document storage, quarantine, ClamAV malware scanning and safe document download are not enabled. Do not upload sensitive source files through any alternate route or treat OCR output as verified accounting data.

This is not yet a fully audited production finance platform. No MFA, email verification/password reset, invitation delivery, granular team administration, outbound email/WhatsApp, accounting/bank integrations, automatic scheduled database backups (the current Neon project does not permit backup schedule creation), restore drill, independent penetration test, or formal legal/privacy contract package is included. One manual Neon snapshot was created before the latest schema expansion. CSV import is limited to 1 MB. The current login throttle is in-memory and resets when the service restarts. Use a restricted DATABASE_URL, unique secrets, written customer authorization and minimum necessary data. Do not promise debt recovery or use this system as a replacement for accounting, legal or compliance advice.
