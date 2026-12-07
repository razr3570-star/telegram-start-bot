# Receivables Resolution Desk — production status

Audit date: 7 December 2026  
Scope: the Receivables Resolution Desk application only.

## Verified in the connected services

- The Render API service is `receivables-resolution-app` at https://receivables-resolution-app.onrender.com, attached to branch `receivables-resolution-site`.
- Neon project `receivables-resolution-desk`, database `receivables`, default branch `main`.
- Neon AI Gateway is enabled. A scoped `ai_gateway:invoke` credential was created and its token plus gateway base URL were stored as Render environment variables. The Render deployment that picked them up completed successfully on 7 December 2026.
- The application already contains SMTP flows for email verification, password recovery and team invitations. It already fails registration and password recovery closed when email is required but SMTP is absent.
- The application already quarantines uploaded documents, calls ClamAV when `CLAMD_HOST` is configured, and only issues download URLs for documents whose scan status is `clean`.
- The API accepts document metadata up to 5 GiB and the browser PDF extraction uses ranged reads. CI has a metadata-boundary test for a 5 GiB file; this is not a real 5 GiB object-storage transfer.
- A point-in-time Neon safety branch, `post-deploy-safety-copy-2026-12-05`, was queried using a temporary read-only compute. Its schema diff against production was empty and all 11 application table row counts matched production at the time of the check. The temporary compute was suspended after verification.

## Still blocked or not yet verified

- SMTP delivery is not configured in the Render service environment: no `SMTP_HOST` or `SMTP_FROM_EMAIL` is present. Real verification, password-reset and invitation emails therefore cannot be delivered until the operator supplies valid SMTP provider settings and a verified sender.
- ClamAV is not connected: `CLAMD_HOST` is absent. Documents correctly remain quarantined and downloads remain blocked. A secured private scanner endpoint must be deployed and configured before clean scans can occur. Its daemon limits (`StreamMaxLength`, `MaxFileSize` and `MaxScanSize`) must be set for the intended document size; the app scan timeout is configurable through `CLAMD_TIMEOUT_SECONDS` (30–3600 seconds, default 600).
- The live AI portfolio endpoint has not yet been exercised with an authenticated owner account. The credential and environment configuration are in place; a real provider request and result review remain to be performed. The CI test exercises the request/response path with a mocked provider.
- No real customer invoice PDF or real 5 GiB upload was available for an end-to-end storage/extraction test. The code path and automated boundary tests are not a substitute for a real transfer.
- Neon rejected automatic snapshot scheduling for this project (`backup schedule creation is not enabled for this project`). The stale 30 November snapshot was replaced with a fresh manual production snapshot, `snap-mute-wind-bihdq0xa`, created 7 December 2026. Do not claim scheduled backups are active.
- The existing branch `restore-drill-snapshot-2026-12-05` comes from the 30 November snapshot and is stale: it contains only four application tables and does not match the current production schema. Do not use it as a current restore target.
- A formal restore drill was completed from the 7 December snapshot into branch `restore-drill-2026-12-07` (`br-quiet-bird-bi4y1qul`). The restored branch had an empty schema diff against production and matching row counts across all 11 application tables (1 workspace, 1 user, 4 activities; zero invoices, payments, documents, tasks, invitations and auth tokens). Its temporary compute was suspended after validation. This verifies restore from the current snapshot; automated recurring backups remain outstanding.
- The production database currently contains one workspace and one user, with zero invoices, payments, documents, tasks and team invitations. No customer pilot or customer-data workflow has been demonstrated.
- Customer readiness remains uncertified. The application has not had an independent penetration test or formal legal/compliance review.

## Operator configuration needed

Set these as encrypted Render environment variables on `receivables-resolution-app`; never commit them to Git:

- SMTP: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_STARTTLS`, `SMTP_USE_SSL`. Keep `REQUIRE_EMAIL_VERIFICATION=true`.
- Scanner: `CLAMD_HOST` and optionally `CLAMD_PORT`, pointing only to a private, authenticated/network-restricted ClamAV service. Do not expose an unauthenticated ClamAV port to the public internet.

The AI Gateway variables are already stored in Render; do not replace or print their values. Provider usage may be billable under the connected Neon plan.

## Safe operating rule

Until SMTP and ClamAV are live and the remaining end-to-end checks pass, treat this as a controlled early-access environment. Do not upload live sensitive customer documents or describe the service as production-certified.
