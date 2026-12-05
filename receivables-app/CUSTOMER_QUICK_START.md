# INVOSIGHT / Receivables Resolution Desk — Customer Quick Start

> Early-access operating guide. This guide describes the current application; it does not certify the service for regulated or production-critical use.

## Before your team starts

The workspace owner should confirm that the service administrator has configured:
- A verified transactional email sender (SMTP), so new users can verify their email, recover accounts and receive invitations.
- A reachable private ClamAV scanner. Until a document scan reports **clean**, that file remains quarantined and cannot be downloaded.
- Private object-storage credentials and a working database connection.
- A tested backup and restore process before any live financial records are treated as the system of record.

Do not upload confidential live customer documents until the scanner, retention policy, access controls and recovery process have been independently reviewed.

## 1. Create and verify a workspace

1. Open the application URL provided by your workspace administrator.
2. Select **Create workspace**.
3. Enter your name, business email, company/workspace name and a unique password of at least 12 characters.
4. Open the verification email and use its one-time link within 24 hours.
5. Return to the application and sign in.

If registration says email delivery is not configured, the service administrator must finish SMTP setup first. Do not turn off email verification to bypass this requirement.

## 2. Add invoices

1. Select **Add invoice**.
2. Upload a PDF, JPG, PNG or WEBP invoice to suggest fields, or enter the fields manually.
3. Review every suggested value. Auto-fill is assistance, not an approval or accounting validation.
4. Confirm invoice number, buyer, amount and due date before saving.
5. Record the actual blocker and assign an owner when known.

PDF auto-fill reads large PDFs in small ranges and reviews up to the first 20 pages. The complete original can be attached separately in the invoice document vault, up to 5 GB per file. Very large or scanned files may still take time and browser memory; OCR output must always be checked by a person.

## 3. Record payments and reconcile

1. Open **Payments** and select **Record payment**.
2. Choose the invoice, amount, date, payment reference and method.
3. The application rejects payments that exceed the remaining invoice balance.
4. Open **Reconciliation** to compare invoice value, recorded receipts and outstanding balance.
5. Investigate differences against your bank statement and accounting system. The application is not a bank feed and does not independently confirm that cash arrived.

## 4. Resolve blockers

1. Open **Resolution priorities** to see the operational review queue.
2. Review the displayed reasons and underlying invoice facts.
3. Create a task with a clear next action, owner, due date and priority.
4. Attach supporting evidence when the document vault is available.
5. Update the blocker and status as the issue changes.

Priority scores are transparent operational triage heuristics. They are not AI predictions, credit assessments, payment promises or guarantees of recovery.

## 5. Manage your team

- **Owner**: manages team invitations and role changes.
- **Admin / Member / Viewer**: permissions are enforced by the application; Viewer is read-only for invoice and operational mutations.
- Invitees receive a single-use link that expires after 7 days. When email is configured, the invitation is sent automatically.
- New invitees must also verify their email before they can sign in.

Enable two-step verification from **Security** using an authenticator app. Store the one-time recovery codes somewhere secure and separate from your password.

## 6. Documents and security

- Uploads are stored in private object storage and scoped to the workspace and invoice.
- The application checks declared file type, filename extension, object size and file signature at upload completion.
- New uploads remain quarantined until ClamAV returns a clean result.
- Downloads are intentionally blocked unless the scan status is **clean**.
- If the scan button reports that the scanner is not connected, do not try to bypass quarantine. Contact the service administrator.

## 7. Reports and communication drafts

- **Reports** summarizes invoiced value, receipts, outstanding value, overdue exposure and task coverage.
- **Export CSV** downloads the invoice register; **Import CSV** accepts the documented invoice columns.
- **Communications** prepares payment-status, missing-document and dispute drafts.
- Drafts are not sent automatically. A team member must review and approve the wording and recipient through their normal business process.

## 8. Known limitations

The current early-access deployment does not provide automatic WhatsApp sending, accounting/banking integrations, automatic payment collection, customer subscription billing, a formal SLA or a certified compliance program. AI analysis is optional and uses aggregate metrics only; it is unavailable until provider credentials are configured. Backup scheduling and an actual restore drill are not complete.

## Getting help

For access or workspace-permission issues, contact your workspace owner. For platform-level incidents, the service operator must publish a verified support contact and incident-response process before paid customer onboarding. Never send passwords, one-time codes, recovery codes or API credentials to support.
