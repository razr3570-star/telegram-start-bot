# INVOSIGHT Privacy Notice — DRAFT FOR LEGAL REVIEW

> **DRAFT — NOT APPROVED FOR CUSTOMER USE.** This document contains placeholders and must be reviewed by qualified counsel and the service operator before it is published or relied upon. Do not treat it as a final privacy notice.

**Effective date:** [INSERT DATE]  
**Service operator / legal entity:** [INSERT FULL LEGAL ENTITY NAME]  
**Registered address:** [INSERT ADDRESS]  
**Privacy contact:** [INSERT VERIFIED PRIVACY EMAIL / CONTACT]  
**Data protection contact (if applicable):** [INSERT DETAILS]

## 1. Scope

This draft describes the proposed handling of personal and business information when customers use INVOSIGHT / Receivables Resolution Desk (the “Service”). The operator must confirm the actual deployment, subprocessors, retention periods, legal bases and jurisdictions before publication.

## 2. Information the Service may process

Depending on how a customer uses the Service, the Service may process:
- Account information: name, business email, password hash, workspace name, role and authentication/security records.
- Receivables information: invoice numbers, buyer/customer names, invoice amounts, due dates, payment entries, references, blockers, notes, tasks and activity history.
- Uploaded evidence: files attached to invoices, filenames, MIME types, sizes, scan status and storage object identifiers.
- Technical information: session identifiers, security tokens, login-attempt metadata, request information and service logs.
- Support information: information a customer voluntarily provides when requesting assistance.

Customers should not upload special-category personal data, government identifiers, bank credentials, card data, health information or unrelated personal files.

## 3. Purposes

The Service is designed to use information to:
- Create and administer customer workspaces and user accounts.
- Manage invoices, receipts, balances, tasks, blockers, reports and supporting evidence.
- Authenticate users, enforce workspace permissions and protect accounts.
- Send account verification, password-reset and team-invitation messages when transactional email is configured.
- Detect malicious uploaded files and prevent downloads until a clean scan is recorded.
- Provide customer support, troubleshoot errors and maintain service reliability.
- Generate optional portfolio analysis from aggregate metrics. The current AI analysis workflow is designed to send aggregate counts and totals rather than buyer names, invoice numbers, notes or uploaded documents. This design must be re-verified before enabling AI for customers.

## 4. Roles and customer responsibilities

The operator must determine whether it acts as a processor/service provider, controller/business, or another role for each processing activity and document the relevant contractual terms. Customers are responsible for having appropriate rights, notices and lawful grounds to upload and process their business records and to invite their team members.

## 5. Service providers and subprocessors

The current deployment uses or is configured to use:
- **Render** for application hosting and deployment.
- **Neon** for PostgreSQL database services and private object storage; optional Neon AI Gateway capabilities may be used if enabled and configured.
- **Transactional email provider:** [INSERT PROVIDER, REGION AND CONTRACT DETAILS AFTER SMTP IS CONFIGURED].
- **Malware scanning:** [INSERT CLAMAV HOSTING/OPERATOR AND DATA-FLOW DETAILS AFTER DEPLOYMENT].

The operator must maintain a current subprocessor list, verify contractual terms, confirm locations and transfer mechanisms, and update this section before launch. Optional AI provider routing and model availability must be disclosed accurately.

## 6. Security

The application includes password hashing, secure session cookies, CSRF protections, rate limiting, workspace-scoped queries, role checks, private object storage, file-signature checks, quarantine status and download restrictions. These controls do not guarantee security. Malware scanning is not operational until a secured ClamAV service is connected. The deployment has not completed an independent penetration test or security audit.

Customers should use unique passwords, enable two-step verification, protect recovery codes, invite only authorized users and promptly remove access when team members leave.

## 7. Retention and deletion

**Operator must complete this section before publication.**
- Account and workspace retention: [DEFINE].
- Invoice, payment, activity and task retention: [DEFINE].
- Uploaded document retention and deletion: [DEFINE].
- Backups, snapshots and disaster-recovery retention: [DEFINE].
- Support and security logs: [DEFINE].
- Deletion request channel and completion target: [DEFINE].

The current Neon project does not have automatic snapshot scheduling enabled. A safety branch is not a substitute for a documented retention or recovery policy.

## 8. International transfers and data location

**Operator must confirm** the actual regions used by Render, Neon, email delivery, malware scanning and any AI provider, and describe applicable cross-border transfer safeguards. Do not publish an assumed data-residency statement without verifying the live service configuration and provider terms.

## 9. Individual rights and requests

The operator must identify applicable privacy laws and provide a verified channel for access, correction, export, deletion, objection and other rights where applicable. Requests should be routed to [INSERT PRIVACY CONTACT] and handled under a documented identity-verification and response process.

## 10. Children

The Service is intended for business users and is not designed for children. The operator must define the minimum user age and process for handling any unexpected child-related information.

## 11. Changes and contact

Changes to this notice will be posted at [INSERT PUBLIC POLICY URL] with an updated effective date. Privacy questions and requests: [INSERT VERIFIED CONTACT].

## Publication checklist

- [ ] Insert legal entity name, address, effective date and contact.
- [ ] Confirm controller/processor roles and execute data-processing terms.
- [ ] Confirm all subprocessors, regions, transfer safeguards and AI disclosures.
- [ ] Define retention, backup, restore and deletion procedures.
- [ ] Define privacy request handling and incident/breach notification process.
- [ ] Obtain legal review and approve before publishing.
