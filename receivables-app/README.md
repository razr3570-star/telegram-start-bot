# Receivables Resolution Desk

Early-access B2B receivables workflow application for manufacturers, wholesalers, distributors and suppliers.

## Customer and legal documents

- `CUSTOMER_QUICK_START.md` — customer-facing setup and operating guide.
- `PRIVACY_POLICY_DRAFT.md` and `TERMS_OF_SERVICE_DRAFT.md` — working drafts only; they contain placeholders and are **not approved for customer use** until the operator fills in the legal entity/contact details and obtains legal review.

## Current application capabilities

- Workspace registration and sign-in; workspace-scoped invoice, payment, task, activity and document records.
- Scrypt password hashing (12–128 character passwords), signed HTTP-only session cookie, CSRF double-submit token, security headers and database-backed login throttling (10 failed attempts per 15-minute IP/email fingerprint window).
- Optional TOTP two-step verification with password re-check for enrollment, authenticator-code checks at sign-in, ten single-use recovery codes and account-wide session revocation after password reset.
- One-time password-reset links (30-minute expiry, single use, rate limited) delivered through configured SMTP.
- Email verification with hashed, expiring, single-use verification tokens; new registrations and invitation acceptance require verification by default. Existing accounts are migrated as verified. Registration is intentionally blocked until SMTP is configured.
- Optional AI portfolio review using anonymized aggregate metrics only. Buyer names, invoice numbers, notes and documents are not sent to the AI provider. Supports the Neon AI Gateway or an OpenAI-compatible endpoint; credentials and usage funding still need to be configured. The explainable priority queue continues to work without an AI key.
- Invoice register with create/update/search, CSV import/export and rules-based blocker suggestions.
- Browser-side invoice intake assistance for PDF/image files. PDF.js reads large PDFs through byte-range slices rather than copying the entire file into one browser memory buffer; auto-fill reviews up to the first 20 pages, and scanned pages use browser OCR. Extracted fields are suggestions and require human review. The original document can be attached through the private document vault (up to 5 GB per file).
- Buyer portfolio, payment register, partial-payment allocation, reconciliation and portfolio reports.
- Resolution tasks, activity history and team member listing/owner-controlled role changes.
- Transparent, workspace-scoped resolution priority queue with overdue, blocker, outstanding-balance, ownership and open-task signals, plus blocker-specific next-action guidance. Scores are operational triage heuristics, not AI predictions or recovery guarantees.
- Operations reporting for open/resolved invoices, unassigned exposure, task completion, overdue tasks, active-task coverage and blocker distribution.
- Communication drafts for payment status, missing documents and disputes. Drafts are not sent automatically.
- Private document storage integration using presigned uploads, workspace-scoped object keys and database metadata.
- Uploaded documents remain quarantined until a ClamAV scan returns clean. Download is blocked unless scan status is clean. The document size column uses BIGINT and the direct-upload endpoint accepts files up to 5 GB per file.
- Health endpoint at `/health`; API documentation endpoints are disabled.

### Resolution priority scoring

The dashboard's priority queue uses a transparent 0–100 operational triage heuristic: overdue age (0–35 points), recorded blocker (5–22), outstanding balance (0–20, logarithmic), missing owner (+5) and no active resolution task (+10). Bands are Critical (75+), High (55–74) and Normal (below 55). The API returns the component scores and reasons. These weights are product heuristics that require customer validation; they are not an AI model, probability of collection, credit score or guarantee of recovery. Teams should review the underlying invoice facts before acting.

## Live deployment status

See [`PRODUCTION_STATUS.md`](PRODUCTION_STATUS.md) for the dated production configuration audit, tested recovery-copy comparison, and remaining external dependencies. Do not treat a configured integration as production-verified until its live end-to-end check has passed.

## Important security and production limitations

This is an early-access application, **not an audited production finance platform**. Do not upload live sensitive customer documents or rely on it as the system of record until the controls below are completed and independently reviewed.

- ClamAV is optional and is not deployed/configured by the application deployment by default. Without `CLAMD_HOST`, files remain quarantined and cannot be downloaded.
- The document scan path requires a reachable, secured ClamAV service. Do not expose an unauthenticated ClamAV TCP port to the public internet.
- Presigned document uploads are direct-to-object-storage. The completion step checks file signatures against the declared MIME type for supported formats, but this does not replace malware scanning, content-disarm/reconstruction, or deeper file validation.
- Email verification, password recovery and optional two-step verification are implemented. Email verification is required for new registrations by default, but verification, password-reset and automatic invitation emails remain unavailable until SMTP settings are configured. Invitation links remain single-use and expire after 7 days; without SMTP they can be created for manual sharing, but new invitees cannot complete verification until email delivery is available.
- AI portfolio review is optional and requires either a Neon AI Gateway credential or an OpenAI-compatible API credential. Provider usage may incur charges. Without it, the application only provides transparent rules-based prioritization; do not describe that heuristic as AI.
- Email/WhatsApp sending, accounting/bank integrations and automatic payment collection are not implemented. Communication endpoints only generate drafts.
- Login throttling is persisted in PostgreSQL and shared across app instances using the same database. It uses an IP/email fingerprint; production concurrency and abuse-resilience still need independent review.
- Automated backup scheduling is not enabled on the current Neon project plan. A manual production snapshot and isolated restore drill were completed on 7 December 2026; this verifies a recovery point but does not provide recurring backups.
- No independent penetration test, formal privacy/legal contract package, compliance assessment or service-level commitment has been completed.
- Neon automatic snapshot scheduling and branch protection are unavailable on the current project plan. A dated manual snapshot and a separately restored validation branch are retained; recurring backups remain unconfigured.
- The app UI uses in-app status notices and confirmation/input dialogs instead of browser alert/prompt dialogs. Billing and customer self-service plan management are intentionally out of scope for this work.
- No live customer pilot or paid-customer validation is implied by the existence of the application.

## Required environment

- `DATABASE_URL`: PostgreSQL connection string.
- `SECRET_KEY`: long, random secret used to sign sessions.
- `NEON_STORAGE_ENDPOINT`, `NEON_STORAGE_REGION`, `NEON_STORAGE_BUCKET`, `NEON_STORAGE_ACCESS_KEY`, `NEON_STORAGE_SECRET_KEY`: private S3-compatible object storage configuration.
- `CLAMD_HOST` and optionally `CLAMD_PORT` and `CLAMD_TIMEOUT_SECONDS` (default 600): private ClamAV network service. Leave the host unset until a secured scanner is actually deployed. Configure the scanner daemon to accept the intended maximum file size (`StreamMaxLength`, `MaxFileSize` and `MaxScanSize`); the application timeout alone cannot override ClamAV daemon limits.
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_STARTTLS`, `SMTP_USE_SSL`, and `PUBLIC_APP_URL`: outbound transactional email for verification, password recovery and invitations.
- `REQUIRE_EMAIL_VERIFICATION`: defaults to `true`; set to `false` only for controlled local tests, never as a workaround for missing production email.
- `NEON_AI_GATEWAY_TOKEN` and `NEON_AI_GATEWAY_BASE_URL`, or `OPENAI_API_KEY` and optionally `OPENAI_BASE_URL`: optional AI provider credentials. Neon chat completions use the branch gateway host with `/v1` appended.
- `OPENAI_MODEL`: optional model identifier for anonymized aggregate portfolio review (default: `gpt-4o-mini`). This may incur external API charges.

Never commit credentials or place them in client-side code. Use least-privilege database and object-storage credentials.

## Deployment

Build command:

```sh
pip install -r receivables-app/requirements.txt
```

Start command:

```sh
cd receivables-app && uvicorn main:app --host 0.0.0.0 --port $PORT
```

The application creates its SQLAlchemy tables at startup. Production schema changes should use reviewed migrations rather than relying on automatic table creation.

## Local tests

```sh
python -m pip install -r requirements.txt pytest httpx
DATABASE_URL=sqlite:////tmp/receivables-test.db SECRET_KEY=test-only-secret-key-that-is-long-enough PYTHONPATH=. pytest -q
```

GitHub Actions also checks Python compilation, browser JavaScript syntax and core API workflows on changes to `receivables-app/**`.

## Rollback and recovery runbook

### Application rollback

1. Pause further releases and record the current live deployment and commit.
2. In the Render service Deploys page, select the last known-good deployment and use Render's rollback action.
3. Verify `/health`, sign-in, workspace dashboard, invoice reads and writes, and document quarantine behaviour.
4. Do not assume an application rollback reverses database schema changes. Check schema compatibility before restoring traffic.

### Database recovery

1. Identify the required recovery point and preserve the current production branch.
2. Restore the selected Neon snapshot into a new branch, not directly over production.
3. Validate schema, row counts and application behaviour against the restored branch using a separate test configuration.
4. Only switch production after an explicit owner-approved recovery decision. A restore can discard writes made after the recovery point.

The existing `prelaunch-safety-copy-2026-12-03` Neon branch is a one-time copy, not a scheduled backup. No automated snapshot schedule or successful restore drill is currently confirmed. Do not claim recovery readiness until a restore has been tested.

## Product boundaries

The application organizes receivables evidence and workflows. It is not a debt collection or legal service, accounting replacement, funds handler, lender, or guarantee of payment recovery. Customer businesses retain control of external communications, settlements, credit decisions, accounting adjustments and legal escalation. Collect only the minimum data needed and obtain customer authorization before processing their records.
