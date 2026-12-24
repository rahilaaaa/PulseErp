# Phase 3 acceptance checkpoint

The final unified Django regression command in `docs/testing.md` passed **427/427** tests. Django system check and migration consistency check passed. The frontend production build passed; lint exited successfully with existing warnings. `git diff --check` passed. The isolated QA-settings submission suite passed **11/11**, and the later same-company scope and policy-precedence focused cases each passed **1/1**.

Project Management remains a separate plugin with controller, service and repository layers. The frontend stays in its own feature directory and uses the Pulse page shell. Shared backend changes register its notification event and configure private storage. No HRMS implementation changed. Review-required submissions stop at **In Review** until Phase 4.

Static frontend review found that direct evidence links bypassed the JWT-bearing API client and submitted evidence history showed counts without file actions. Task Details now downloads through the authenticated client and lists submitted files and links. Draft editing controls require submission capability, so a view-only auditor sees history without the editor. These fixes still need browser acceptance.

## Evidence and limits

The backend enforces 25 MiB per image, 25 MiB per document, 100 MiB per video, 10 attachments and 150 MiB aggregate attachment bytes per submission. Set `PULSE_PM_MAX_SUBMISSION_BYTES` to configure the aggregate limit. Uploads lock the submission row before checking count and total bytes, so simultaneous uploads serialize. A focused API test checks that a second individually valid file is refused when it crosses the aggregate limit. A separate simultaneous-request stress run remains useful before release.

Extension and content checks do not rely on client MIME data. **Malware scanning or a quarantine gate is mandatory before production release.** Remote object storage needs safe listing before scheduling the abandoned-file cleanup command there.

The isolated QA-settings API suite exercises an actual PNG upload and byte-for-byte authenticated download, a spoofed client MIME value, invalid image bytes, an executable extension, per-file and aggregate limits, attachment count, cross-company denial, and draft/submission validation. A separate same-company scope-denial case passed. Actual JPEG, WebP, PDF, DOCX, XLSX, CSV, TXT, MP4 and WebM uploads remain unverified. So do storage-failure recovery, old-file cleanup, and a simultaneous upload stress test. These are release acceptance gaps, not passed checks.

## Migration and backup

Migration 0005 creates policy, submission, attachment, link and audit tables, adds policy and reviewer fields, and backfills tasks with an empty snapshot to the safe system default. It preserves task IDs, assignees and statuses. The backfill points reviewer fields at the project manager; an existing manager who is also the assignee, inactive, or lacks review permission will need an explicit eligible reviewer before submission. Applying 0005 to persistent `pulse` requires separate approval.
The persistent `pulse` database currently has **zero Project Management tasks**, so the expected backfill impact there is zero rows. The schema additions and new empty tables remain the expected database changes.

A fresh dump of persistent `pulse` was made on 2026-12-19 as `private_backups/pulse_20261219_193232.dump` (235436 bytes; SHA-256 `c0c429c4bdddd649ced16143a0aecad6b7186d2edc3c8e8e0173985fb53af71b`). It restored to `pulse_pm_backup_verify_20261219`, which has 72 migration records and shows 0005 unapplied. The backup directory is excluded from Git; its directory and dump ACLs permit only Rahila MK, the current sandbox account, Administrators and SYSTEM. No persistent roles or demonstration records were changed.

## Manual QA checklist

The QA frontend at `http://127.0.0.1:5174` redirected the task URL to login. There was no authenticated QA browser session, so post-fix workflow and responsive visual acceptance remain unverified. Use only isolated QA accounts and database:

1. As a manager, check Project Management navigation and policy list, create, edit, default and deactivate actions. Check validation, project default, task override, effective source and reviewer selection. Compare alignment, typography, spacing, forms, tables, buttons and errors with HRMS at desktop and narrow widths.
2. Create a QA task requiring a description and one image or document. As the employee, check My Tasks and Task Details, start work, create/edit/reopen a draft, upload and remove draft evidence, add/remove an HTTPS link, trigger mandatory evidence errors, and submit. Confirm **In Review**, immutable submitted evidence and history.
3. Repeat with a review-free policy; confirm valid submission completes the task and generic task updates cannot complete it.
4. Upload and download valid JPEG, PNG, WebP, PDF, DOCX, XLSX, CSV, TXT, MP4 and WebM. Try invalid extensions, spoofed MIME, bad content, per-file and aggregate oversize, and attachment count. Simulate storage failure; run cleanup against an old unreferenced QA file. Check submitted evidence cannot be removed.
5. As an auditor, confirm permitted read-only access. As an unauthorized user and in another company, confirm the attachment cannot be viewed or downloaded. Check upload progress, errors and narrow-layout behavior.

## Phase 4 plan

Use HRMS leave approval's scoped, row-locked decision service as a reference. Add a permission-scoped **Task Reviews** page and review APIs. Revalidate active membership, review permission, task scope and non-self-review on every action. Lock task and submission rows and require the expected version and status for concurrent decisions. Approval completes the task; requesting changes requires feedback and reopens it for a new numbered draft while preserving history. Support audited reviewer reassignment, scoped task comments and ordered activity history. Emit deduplicated notifications after commit through the existing notification service, Redis and WebSocket feed, with optional email through existing Celery tasks and preferences. Cover dynamic permission changes and tenant isolation in tests. Do not create another notification system.

## Checkpoint

Proposed commit: `feat(project-management): add submission policies and private evidence management`. Exclude QA settings, evidence, backups, environment files, credentials, QA records, logs, caches and generated output. Do not commit, migrate persistent `pulse`, push, merge, deploy or start Phase 4 until separately approved.
