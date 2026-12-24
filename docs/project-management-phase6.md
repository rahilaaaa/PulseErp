Written for: engineers and the reviewer who will decide on the Phase 6 checkpoint.

# Project Management: Phase 6 (evidence scanning and email outbox)

**Current branch update (24 December 2026):** Malware scanning has been removed from Project Management. Attachments are available after the existing format and size validation, subject to normal permissions. Migration `0011_remove_evidence_scanning` removes scan state from submission and comment attachments. The scanning implementation and verification notes below are historical; the email outbox remains in use.

This document describes what Phase 6 implements, how it is verified, and what is not yet verified. Anything not listed as implemented is not claimed.

Status: **implemented and tested against ClamAV 1.5.5 in WSL Ubuntu. Official `main.cvd`, `daily.cvd`, and `bytecode.cvd` are present; real daemon and employee workflow tests pass. Both migrations appear applied to the persistent `pulse` database at 08:49 UTC on 20 December 2026; this run did not perform them. A new current-state backup and restore are verified below, while evidence of a pre-migration backup and rehearsal is unavailable. Final unified regression and manual frontend acceptance remain pending. Not committed.**

## Scope

1. Malware scanning of submission evidence through a ClamAV daemon (`clamd`), run asynchronously by Celery.
2. A minimal scan state on each evidence file, with quarantine rules for submit, download and approval.
3. A durable email outbox in PostgreSQL, dispatched by Celery Beat.

Out of scope: any new Project Management feature.

## Architecture and access rules

The Project Management request path remains controller → service → repository. Controllers enforce active company membership, installed and enabled module status, and the declared capability; services enforce project membership, record ownership, tenant scope, submission policy, and lifecycle rules. Background scans bypass the module gate intentionally so already uploaded evidence can finish scanning. They do not grant any download or review access. The global mutation lock order remains Project → Task → Submission. Notification persistence lives in the core `notifications` app; its outbox uses the ORM directly.

| Operation | Capability | Additional rule |
| --- | --- | --- |
| Upload evidence | `attachments.upload` | Uploader can edit the draft and belongs to the company/project |
| Request rescan | `attachments.upload` | Same draft edit right; attachment must be `failed` |
| Download evidence | `attachments.download` | Normal visibility and module checks; scan must be `clean` |
| Submit draft | `submissions.create` | Policy requirements and all attached evidence clean |
| Approve review | `submissions.review` | Current reviewer only; all evidence clean |
| Request changes | `submissions.review` | Current reviewer only; may proceed while scan is unresolved |

The 49 permission definitions, task scopes, project completion and archive rules are described in [Phase 5](project-management-phase5.md). The frontend reflects server state but does not grant access. API responses do not permit clients to set scan status, attempts, digest, or verdict fields.

## Malware scanning

### Components

| Piece | Location |
| --- | --- |
| Scanner client (`zINSTREAM`, `zPING`, `zVERSION`) | `services/malware.py` |
| Scan state machine and gates | `services/scanning.py` |
| Scan repository queries | `repositories.py` (`claim_scan`, `finish_scan`, `schedule_scan_retry`, `reset_failed_scan`, `scan_due_attachment_ids`, `attachment_for_scan`) |
| Celery tasks | `tasks.py` (`scan_evidence_attachment`, `sweep_evidence_scans`) |
| Upload and rescan | `services/submissions.py` (`add_attachment`, `rescan_attachment`, `download_attachment`) |
| Review gate | `services/reviews.py` (`decide_submission`) |
| API | `POST /attachments/<id>/rescan/` (permission `attachments.upload`, returns 202) |
| Schema | `models.py` (`TaskSubmissionAttachment`), migration `0008_evidence_scan_state` (recorded as applied in `pulse`) |
| UI | `TaskDetailsPage.tsx` (status label, Rescan button, notice, 5 s polling while a scan is pending) |

### Scan states

| State | Meaning | Download | Submit | Approve |
| --- | --- | --- | --- | --- |
| `pending` | Not yet scanned, or a scan is in progress | blocked (409) | blocked | blocked |
| `clean` | Scanned clean, and the stored digest matches the upload | allowed | allowed | allowed |
| `infected` | Scanner reported a signature | blocked | blocked until removed | blocked |
| `failed` | Scan could not complete (rejected, unreadable, retries exhausted, content changed) | blocked | blocked until rescanned or replaced | blocked |

Failure modes are fail-closed. Every error path ends in `pending` (retry), `failed` or `infected`. None ends in `clean`.

### Flow

1. Upload: size is checked against the scanner limit (`PULSE_PM_CLAMAV_MAX_STREAM_BYTES`, default 100 MB) and refused above it. The SHA-256 of the upload is stored. The row is created as `pending`. The scan is scheduled with `transaction.on_commit`, so a rolled-back upload never enqueues a scan.
2. Worker: `run_scan` claims the row with a conditional `UPDATE` (lease = `scan_next_attempt_at`, default 900 s). A row whose lease is held is skipped. The lease deadline also acts as a claim token, so an expired worker cannot overwrite a newer result.
3. The file is streamed to clamd. The worker hashes the bytes the scanner actually read. A size mismatch or a digest mismatch with the stored hash marks the row `failed` ("The stored content changed after upload.").
4. Result: `OK` → `clean`; `<signature> FOUND` → `infected`; size-limit reply → `failed` (permanent, `ScanRejected`); garbage, timeout or connection error → retry with exponential backoff (`PULSE_PM_EVIDENCE_SCAN_BACKOFF_SECONDS`, capped at 3600 s), and `failed` after `PULSE_PM_EVIDENCE_SCAN_MAX_ATTEMPTS` (default 5).
5. `sweep_evidence_scans` runs every 2 minutes. It enqueues `pending` rows whose enqueue was lost (created more than 2 minutes ago with no lease) and rows whose lease or backoff has expired.
6. Rescan: only `failed` rows can be rescanned, by users with `attachments.upload` and edit rights on the draft. A rescan resets attempts and is audited (`submission.evidence_rescan_requested`).

### Legacy evidence (before migration 0008)

- Existing rows default to `pending`. They are **not** auto-marked clean.
- Until the sweep scans them, these files cannot be downloaded, submitted or approved. Submissions containing them must wait for the sweep.
- If clamd is not running, the sweep retries and then marks them `failed`. A rescan is then needed once clamd is available.
- Operational impact: after migration, the first sweep will scan all existing evidence. Size the scanner and the 2-minute sweep batch (200 rows per sweep) against the evidence volume.

### Module lifecycle decision

- Scanning continues while the Project Management module is disabled. This is intentional: evidence uploaded before a disable must not be stranded in `pending`.
- Downloads and the rescan endpoint are blocked while the module is disabled (both tested). Re-enabling restores access to clean files.
- Covered by `ModuleLifecycleScanTests` (disable → download 403 → scan still completes → re-enable → download 200).

### Settings

| Setting | Env | Default |
| --- | --- | --- |
| `PROJECT_MANAGEMENT_CLAMAV_HOST` | `PULSE_PM_CLAMAV_HOST` | `127.0.0.1` |
| `PROJECT_MANAGEMENT_CLAMAV_PORT` | `PULSE_PM_CLAMAV_PORT` | `3310` |
| `PROJECT_MANAGEMENT_CLAMAV_CONNECT_TIMEOUT_SECONDS` | `PULSE_PM_CLAMAV_CONNECT_TIMEOUT` | `5` |
| `PROJECT_MANAGEMENT_CLAMAV_READ_TIMEOUT_SECONDS` | `PULSE_PM_CLAMAV_READ_TIMEOUT` | `120` |
| `PROJECT_MANAGEMENT_CLAMAV_CHUNK_BYTES` | (fixed) | 64 KB |
| `PROJECT_MANAGEMENT_CLAMAV_MAX_STREAM_BYTES` | `PULSE_PM_CLAMAV_MAX_STREAM_BYTES` | 100 MB |
| `PROJECT_MANAGEMENT_CLAMAV_MAX_DATABASE_AGE_DAYS` | `PULSE_PM_CLAMAV_MAX_DATABASE_AGE_DAYS` | 3 |
| `PROJECT_MANAGEMENT_EVIDENCE_SCAN_MAX_ATTEMPTS` | `PULSE_PM_EVIDENCE_SCAN_MAX_ATTEMPTS` | 5 |
| `PROJECT_MANAGEMENT_EVIDENCE_SCAN_LEASE_SECONDS` | `PULSE_PM_EVIDENCE_SCAN_LEASE_SECONDS` | 900 |
| `PROJECT_MANAGEMENT_EVIDENCE_SCAN_BACKOFF_SECONDS` | `PULSE_PM_EVIDENCE_SCAN_BACKOFF_SECONDS` | 60 |

`ClamAVScanner.health()` (`zPING` and `zVERSION`) reports unreachable daemons and stale databases. Administrators can run `python manage.py check_pm_scanner`; it exits nonzero if health fails, pending evidence exceeds 200, any scan has been pending for over 10 minutes, or more than 10 scans failed in the past hour. It includes submission and comment attachments. Options `--max-pending`, `--max-overdue`, and `--max-recent-failures` adjust those thresholds. It reports counts and a generic failure reason, not the scanner address. No ordinary-user API exposes it.

## Email outbox

### Behaviour

- `notify()` writes an `EmailOutbox` row inside the caller's transaction, for recipients whose preferences enable email. If the caller rolls back, the row is not written.
- The row has a unique `dedupe_key` (`email:{key}:{user_id}`), so an email for a keyed event is queued once per recipient, independent of in-app rows. This resolves the Phase 5 limitation.
- Dispatch: `dispatch_email_outbox` runs every minute (Beat). A kick is also sent after commit for latency. The kick is an optimisation only; the Beat dispatcher is the durable path.
- Claims use `select_for_update(skip_locked=True)` in a short transaction. States: `pending`, `processing` (with `claim_token` and `lease_expires_at`), `sent`, `failed`.
- A worker whose lease expired cannot overwrite a row that another worker reclaimed (`_record` updates only when the token matches).
- Retries use exponential backoff from `NOTIFICATION_EMAIL_RETRY_BASE_SECONDS`, capped at `NOTIFICATION_EMAIL_RETRY_MAX_SECONDS`. After `NOTIFICATION_EMAIL_MAX_ATTEMPTS` the row is `failed`.
- Inactive recipients or recipients without an email address are marked `failed` without sending.
- Title, body and link are blanked when a row is sent or failed. Sent and failed rows are purged after 30 days.

Deleting a finished outbox row also deletes its unique email dedupe key. Effective email-only dedupe therefore lasts at least 30 days after creation, plus any delay before the purge batch reaches the row. A historical event replayed after purge can enqueue email again if it has no surviving in-app dedupe row. Scheduled Project Management deadline reminders have a separate permanent unique `TaskDeadlineReminder` ledger; their normal runs cannot recreate old reminder events. Other producers must not assume outbox dedupe persists forever. Pending and processing rows are not purged.

### Delivery guarantee

**SMTP delivery is at-least-once, not exactly-once.** If the process crashes after the SMTP server accepts the message and before the row is marked `sent`, the lease expires and the message is sent again. A duplicate email is possible. This must be stated to users of the feature. Exactly-once delivery would require provider-side idempotency keys, which SMTP does not offer.

### Architecture note

The outbox lives in the `notifications` app and uses the ORM directly, following that app's existing convention. It is not behind a repository. This is a deliberate inconsistency with the Project Management plugin, recorded as a finding rather than refactored in Phase 6.

## Verification

Before signature recovery, the explicit unified regression command `PULSE_PM_CLAMAV_INTEGRATION=1 python manage.py test apps pulse_plugin_hrms pulse_plugin_project_management --noinput` discovered **614 tests: 613 passed, 1 failed, 0 skipped**. The failure was the real daemon health assertion while `main.cvd` was missing. After the vendor cooldown, the focused real daemon test and complete employee evidence workflow both passed. The final requested command, `PULSE_PM_CLAMAV_INTEGRATION=1 python manage.py test . pulse_plugin_project_management.tests --noinput`, discovered **617 tests: 617 passed, 0 failures, 0 errors, 0 skips**, exit 0, in 1,378.621 seconds. The real daemon test ran and passed. Django system checks, `makemigrations --check --dry-run`, `migrate --plan` (no operations), frontend production build, frontend lint, and `git diff --check` all exited 0. Lint reported 40 warnings; Vite reported a large-chunk warning. The default Django discovery command found 429 core tests and passed, but does not discover the plugin suites.

The table below identifies the focused coverage; its row counts are not additive to the unified total.

| Area | Tests | Notes |
| --- | --- | --- |
| Clamd protocol (`ClamAVProtocolTests`) | 10 | Local fake clamd over TCP: clean, infected, size limit, garbage, timeout, unreachable, oversize refused before send, health fresh/stale/unreachable |
| Scan state (`ScanStateTests`) | 17 | Gates, retries with backoff, bounded attempts, digest and missing-file failures, storage failure creates no record, commit-only scheduling, outsider and cross-company access |
| Recovery (`SweepAndRecoveryTests`) | 5 | Lost enqueue, expired lease, legacy pending, rescan recovery, beat registration |
| Concurrency (`ConcurrentScanTests`) | 1 | A second worker skips while the lease is held |
| Review gate (`ReviewGateTests`) | 4 | Approval refused while pending or failed; changes-requested allowed |
| End-to-end (`ScannedEvidenceWorkflowTests`) | 1 | Infected blocked → removed → clean submit → changes requested → resubmit → approved |
| Module lifecycle (`ModuleLifecycleScanTests`) | 1 | See above |
| Real ClamAV (`RealClamAVIntegrationTests`) | 1 (passed after recovery) | `PULSE_PM_CLAMAV_INTEGRATION=1`: healthy daemon, in-memory EICAR detected, harmless text clean |
| Outbox (`test_email_outbox.py`) | 23 | Queueing matrix, dedupe and rollback, dispatch, retry, lease recovery, stale-worker protection, purge, concurrency |
| Task endpoint query budgets (`test_query_budgets_tasks.py`) | 1 | Query counts for project, task, submission, activity and review endpoints at baseline vs larger data |
| Local endpoint latency (`test_phase6_latency.py`) | 1 | Ten endpoint samples, three warm requests each, on a disposable PostgreSQL test database |
| Combined Phase 6 scenarios (`test_phase6_scenarios.py`) | 3 | A: project creation through completion; B: real scanned evidence, changes, resubmission, approval; I: failure, blocked access, retry, cleanup and history |

Fixtures: EICAR is used only in memory. On this Windows machine Defender quarantines the EICAR file on disk, so disk fixtures use the harmless marker `TEST-INFECTED-FIXTURE`. No real malware is used.

### Business scenario results

These are automated backend results; manual frontend acceptance remains separate.

| Scenario | Verification and observed result | Status |
| --- | --- | --- |
| A. Creation through completion | Combined API test creates a project, adds employee, assigns and starts task, submits, approves and completes; final rows and completion permission checked | Pass |
| B. Employee evidence workflow | Combined test uses real clamd for clean uploads, then changes requested, resubmission and approval; both versions remain clean and task completes | Pass |
| C. Reviewer reassignment | Review and concurrency tests revoke the previous reviewer | Pass |
| D. Unauthorized access | Tenant and permission tests reject cross-project/company access | Pass |
| E. Unfinished completion | Lifecycle tests block project completion | Pass |
| F. Archive and history | Lifecycle tests preserve records and make archive read-only | Pass |
| G. Reminder deduplication | Ledger and race tests create one reminder per period | Pass |
| H. Module disablement | Normal access and rescan blocked while background scan can finish | Pass |
| I. Scanner failure and cleanup | Combined test fails closed, blocks download and submit, authorizes rescan, recovers clean, deletes removed file, and preserves submitted evidence | Pass |
| J. Preferences and outbox failures | Notification/outbox tests preserve the business transaction and retry delivery | Pass |

## ClamAV development installation and recovery

Development installation was performed in WSL Ubuntu 26.04 on 20 December 2026. Ubuntu is stored on C:; before installation C: had about 17 GB free and D: about 167 GB visible from WSL. WSL reported 7.1 GiB available memory and 2 GiB swap. Redis was listening on WSL loopback 6379, Windows PostgreSQL was running, and 3310 was free. The package transaction added eight packages, downloaded 16.4 MB, and estimated 50.7 MB installed size, excluding signatures and runtime memory. No Docker or paid service was added.

`clamav-daemon`, `clamav-freshclam`, and `clamdscan` are installed from Ubuntu packages (ClamAV 1.5.5). `/etc/clamav/clamd.conf` sets `TCPAddr 127.0.0.1`, `TCPSocket 3310`, `StreamMaxLength 100M`, `MaxFileSize 100M`, `MaxScanSize 512M`, `MaxRecursion 16`, `MaxFiles 10000`, `AlertExceedsMax yes`, `MaxThreads 2`, `ReadTimeout 120`, `CommandReadTimeout 30`, `MaxScanTime 120000`, and `EnableVersionCommand yes`. This matches the largest supported Pulse evidence file, a 100 MB video. The alert setting prevents content truncated at archive limits from receiving an `OK` verdict. The daemon binds only to WSL loopback; do not publish it on a public interface.

The updater initially received HTTP 429 for `main.cvd` and respected its cooldown. On 21 December 2026, its single service process downloaded and validated `main.cvd` version 63 (3,287,027 signatures); `daily.cvd` version 28217 (355,844 signatures) and `bytecode.cvd` version 339 (80 signatures) were current. `clamd` was restarted once to load them and is active on `127.0.0.1:3310` only. `clamdscan --version` reported `ClamAV 1.5.5/28217/Sun Dec 20 06:27:02 2026`. Django's `check_pm_scanner` returned healthy with zero pending, overdue, or recent failed scans. The real test passed harmless clean content and detected EICAR in memory. A separate Windows Celery 5.7 solo worker, using a disposable restored PostgreSQL database and isolated Redis database 14, queued and completed a real evidence scan as `clean` with engine `clamav` in one attempt. Those temporary resources were removed after verification.

After loading, `clamd` used about 988 MB RSS; WSL had 6.2 GiB available and no swap in use. The daemon had consumed about 74 seconds of CPU in its first 2 minutes 39 seconds, mostly loading signatures. FreshClam's main-database validation peaked at about 489 MB. These are local measurements, not production capacity estimates. FreshClam's attempted automatic reload notification was rejected because clamd's reload command is disabled; a bounded daemon restart loaded the verified databases. Its `SelfCheck 3600` also remains configured.

For operation: check `wsl -d Ubuntu -- systemctl status clamav-freshclam --no-pager`; verify `main.cvd`, `daily.cvd`, and `bytecode.cvd` in `/var/lib/clamav`; restart with `wsl -d Ubuntu -u root -- systemctl restart clamav-daemon` when a new database must be loaded. Verify loopback port 3310 and run `python manage.py check_pm_scanner` in the backend. Keep Celery worker and Beat running for normal scans. WSL must remain running for Windows Django and Celery to reach its loopback daemon.

### Production scanner prerequisites

- A `clamd` daemon on a private network interface, reachable from the Django and Celery workers. It must not be exposed publicly.
- `StreamMaxLength` in `clamd.conf` at least `PULSE_PM_CLAMAV_MAX_STREAM_BYTES` (100 MB by default).
- `MaxScanSize`, `MaxFileSize`, `MaxRecursion` and `MaxFiles` set to values that do not reject files the application accepts.
- `freshclam` running on a schedule, so signature databases are not older than `MAX_DATABASE_AGE_DAYS`.
- Run `RealClamAVIntegrationTests` with `PULSE_PM_CLAMAV_INTEGRATION=1` after installation. Only then can real scanning be claimed as accepted.

## Deployment requirements

- Migrations: `pulse_plugin_project_management.0008_evidence_scan_state` (additive scan fields and `pm_attach_scan_due_idx`) and `notifications.0002_email_outbox` (new table `notification_email_outbox`). Both appear in the persistent `pulse` migration ledger with timestamps 08:49:10 and 08:49:09 UTC respectively. This acceptance run did not execute those migrations. The earlier agent session log ended at 08:46 UTC; terminal history contains migration commands without timestamps, so the 08:49 application cannot be attributed to a known operation. No pre-migration backup, rehearsal, or worker coordination for that application could be verified. The previous repository backup files predate it.
- Current-state backup: `D:\Pulse Backups\pulse_phase6_current_20261220T130828Z.dump` (outside Git), 287,803 bytes, SHA-256 `2289cf1d5a5817671b5b87c75c0a1374688d3b90dc7478513facb47a86431909`. The checksum was calculated again independently with `Get-FileHash`. `pg_restore --list` succeeded, and a disposable database restore verified both migration records, the outbox table, and row counts before that database was removed. This verifies a **post-migration** backup only.
- Read-only live schema comparison passed for all seven added attachment fields (types, lengths, nullability), the outbox columns, both due indexes, the unique dedupe key, and two validated outbox foreign keys. `migrate --plan` has no operations. Current row counts: one project, zero tasks, submissions, attachments, and outbox deliveries. Historical data preservation cannot be inferred from a current count alone.
- Celery worker and Celery Beat must both run. Beat entries: `project-management-evidence-sweep` (every 2 min) and `notifications-email-outbox-dispatch` (every minute).
- Redis (broker) and the existing SMTP settings must be configured.

## Local performance sample

`Phase6LatencySample` uses a disposable PostgreSQL test database with 2 companies, 2 projects, 11 tasks, and 3 reviews. It warms each endpoint once, then records three sequential Django test-client requests. Results below are milliseconds and SQL query counts from one run on this development machine. Authentication, serialization, and local database work are included; browser rendering, network transit, concurrent load, and production-sized data are not.

| Endpoint | Three requests (ms) | Queries per request |
| --- | --- | ---: |
| Project list | 38.4, 38.9, 38.0 | 14 |
| Task list | 167.7, 187.6, 164.5 | 13 |
| Task Details | 41.6, 52.0, 46.9 | 10 |
| Task Reviews | 29.3, 28.0, 28.1 | 8 |
| Overview | 56.1, 54.1, 61.3 | 12 |
| Calendar | 96.0, 79.1, 105.9 | 11 |
| Project progress report | 69.4, 70.9, 72.0 | 13 |
| Workload | 61.3, 47.8, 59.8 | 11 |
| Submission history | 118.2, 122.4, 106.1 | 17 |
| Activity history | 74.2, 77.2, 89.4 | 12 |

Read-only `EXPLAIN` on the persistent development database selected `Index Scan using pm_task_assignee_due_idx` for an assignee and due-date predicate and `Index Scan using pm_submission_status_time_idx` for a status and submission-time predicate. These plans establish index use for the sampled predicates only; they do not establish production-scale latency.

## Troubleshooting

- Evidence stuck `pending`: check the worker and Beat are running; check clamd reachability (`PULSE_PM_CLAMAV_HOST`/`PORT`). The sweep re-enqueues within about 2 minutes.
- Evidence `failed` with "malware scanning" messages: check clamd logs. After it is healthy, use Rescan.
- Approvals blocked with an evidence message: wait for scans, or remove or rescan the blocked file.
- Emails not arriving: check `notification_email_outbox` rows. `pending` with rising `attempts` means SMTP is failing. `failed` means retries were exhausted; `last_error` records the reason.

## Known limitations

- Real ClamAV clean and EICAR verdicts, Django health, and a separate Celery worker scan were verified in development. Further operational and production-scale load behavior remains unverified.
- Existing evidence is not scanned until the sweep runs, and cannot be used until then. The current `pulse` database has no evidence attachments.
- Email delivery is at-least-once; duplicates are possible after a crash between SMTP acceptance and the `sent` update.
- The outbox does not use the repository layer used by the plugin.
- Quarantine is a database state (`pending`, `failed`, `infected`) on the existing private storage. Files are not moved to a separate quarantine location.
- Query budgets, latency and index benefit are measured on small local datasets only.
- Scanner health is an administrator command, not a UI or automated alert. Queue thresholds require local operational tuning.
- Frontend lint warnings: the three Phase 5 warnings (CalendarPage, ReportsPage, MyTasksPage) are unchanged by approval. Two pre-existing warnings in TaskReviewsPage are also reported.

## Manual acceptance checklist

- Upload a plain text file; confirm it shows "Scanning for malware…" then "Clean" after the worker runs.
- On a non-production clamd only, upload the standard EICAR test string; confirm the submit is blocked and Remove works.
- Make clamd unreachable; confirm the file moves to `failed` after retries and Rescan works once clamd is back.
- Disable the module; confirm downloads return 403 and re-enabling restores them.
- Trigger a deadline reminder with email enabled; confirm one outbox row is created and sent by the dispatcher.
- Restart the worker mid-dispatch; confirm the row is recovered after the lease expires.
