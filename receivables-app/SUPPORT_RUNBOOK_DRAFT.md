# INVOSIGHT Support and Incident Runbook — DRAFT

> Internal operating draft. A support inbox, named operator, staffed coverage window, ticketing system and response targets have not yet been configured. Do not publish response-time promises until these exist.

## Required before paid launch

- [ ] Name the legal service operator and accountable incident owner.
- [ ] Publish a verified support email or ticket portal: [INSERT CONTACT].
- [ ] Define support hours, holidays, escalation contacts and severity-based response targets.
- [ ] Connect error monitoring and alert delivery to an owned mailbox/on-call channel.
- [ ] Define an incident log and customer communication process.
- [ ] Define privacy/security incident escalation and applicable notification obligations.
- [ ] Test the process with a simulated outage and a simulated unauthorized-access report.

## Support intake

Collect only the minimum necessary:
- Customer/workspace name and verified account email.
- Approximate time of the problem and timezone.
- Page or workflow involved and steps to reproduce.
- Exact error text, request ID or screenshot with sensitive values redacted.
- Browser/device details and whether the issue affects one or multiple users.

Never request or accept passwords, MFA codes, recovery codes, API keys, bank credentials, full payment-card data or unredacted customer invoices through ordinary support email.

## Severity classification

| Severity | Example | Required handling |
|---|---|---|
| P1 — Critical | Confirmed cross-workspace data exposure, suspected credential compromise, widespread outage, corrupted production financial data | Escalate immediately to the incident owner; preserve logs; restrict affected access; follow legal/security notification advice |
| P2 — High | Core sign-in, invoice or payment workflows unavailable to multiple customers; document access unexpectedly blocked | Escalate to application operator; investigate service and database health; provide customer status updates |
| P3 — Normal | Single-user workflow issue, incorrect report display, non-critical feature defect | Reproduce, record affected version and prioritize a fix |
| P4 — Low | How-to question, cosmetic issue, feature request | Respond with the customer guide or add to product backlog |

Response and resolution targets: [DEFINE AFTER STAFFING AND SERVICE-LEVEL DECISION].

## Technical triage

1. Confirm whether the issue is reproducible and identify the deployed commit and Render deployment.
2. Check the Render service events, deploy status, application logs and CPU/memory metrics.
3. Check the /health endpoint for database, private storage, scanner, email and AI configuration flags.
4. For document issues, confirm the file is in the expected scan state. Never bypass quarantine or manually mark a file clean without a successful scan from the trusted scanner.
5. For account issues, verify workspace membership and role using the least-privilege process. Never ask for a user's password or recovery code.
6. For data discrepancies, compare the invoice and payment entries with the customer's authoritative accounting/bank records. Do not alter records without a documented customer instruction and audit trail.
7. Record root cause, impact, affected version, mitigation, customer communication and follow-up work.

## Incident response

1. Declare an incident and assign one incident owner.
2. Preserve relevant logs, timestamps, deployment IDs and database state.
3. Contain the issue. If there is suspected data exposure, disable the affected integration or access path rather than deleting evidence.
4. Assess affected customers, data categories, likely impact and applicable notification duties with qualified counsel.
5. Communicate verified facts, mitigations and next update time. Do not speculate.
6. Recover only after the fix is tested; validate login, workspace isolation, invoice/payment reads and writes, document quarantine and downloads.
7. Complete a post-incident review with preventive actions and owners.

## Current operational gaps

- No public support contact or ticketing workflow has been configured.
- Render deployment failure notifications are set to the platform default, but application error alert routing has not been configured.
- The /health endpoint exists, but the Render service health-check path is not configured in the service settings.
- ClamAV is not connected; uploaded documents remain quarantined.
- SMTP is not configured; new registration and invitation acceptance require verification and therefore fail closed until SMTP is connected.
- Automated backup scheduling is unavailable on the current Neon project plan; a restore drill from an older snapshot succeeded to a separate branch, but a current-point restore drill and scheduled backup process remain incomplete.
- No independent security review or penetration test has been completed.
