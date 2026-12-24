# Phase 6 final security and integration acceptance

Status: **IMPLEMENTED; USER-CONFIRMED PASS** for manual acceptance. The user confirmed on 2026-12-23 that Phase 6 manual acceptance passed overall; no per-row observations were supplied. Codex reviewed source and wrote focused regression tests but executed no test suite, browser, API probe, server, QA seed, migration, or database operation. Production readiness additionally depends on the separate gates below.

## Preparation and local startup

Use only a disposable `pulse_qa_*` database. Reuse the Phase 4/5 QA data if its state is known, or follow the exact fresh-database PowerShell commands in [`PHASE4_ACCEPTANCE.md`](PHASE4_ACCEPTANCE.md#isolated-local-setup-powershell). Phase 6 adds **no migration**. In the backend terminal from the repository root:

```powershell
$env:PULSE_QA_DATABASE_NAME = 'pulse_qa_phase4_core'
$env:PULSE_QA_CONFIRM_DATABASE = 'pulse_qa_phase4_core'
$env:DJANGO_SETTINGS_MODULE = 'qa_settings'
$env:PYTHONPATH = "$PWD\scripts\qa\hrms-phase3c;$PWD\backend"
& .\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8100 --noreload
```

In another terminal:

```powershell
cd frontend
$env:VITE_API_BASE_URL = 'http://localhost:8100/api'
npx vite --host 127.0.0.1 --port 5180 --strictPort
```

Open `http://localhost:5180`. Set the Phase 4 QA-only password if reseeding, never a persistent credential. The Phase 4 persona table is in [`scripts/qa/phase4-core/README.md`](../../../scripts/qa/phase4-core/README.md). For HRMS checks use a separate fresh disposable `pulse_qa_*` database with the Phase 3C seed and [`hrms-phase3c-qa-runbook.md`](../../audits/hrms-phase3c-qa-runbook.md). Its attendance rerun correction has not yet been executed; confirm it on QA only. The Project Management scenarios can use the Phase 5 synthetic project/tasks created for `p4-pm-member@qa.invalid`.

## Manual checklist

Record each row's date, account, selected company, action, observed UI/API result, and pass/fail. Use browser network tools or an API client with the QA account's own token for direct API denials; a hidden control alone does not prove enforcement.

| # | Surface / account | Action and expected result |
|---|---|---|
| 1 | `/dashboard`, `/roles`, `p4-owner` | Switch Alpha to Beta and back. Nav, Overview widgets, role list, and task data follow the selected company; Alpha data never appears in Beta. |
| 2 | `/roles`, owner and role manager | Verify `company-admin` is read-only and cannot be assigned by ordinary role/member flows. Non-protected system roles can be edited only with the needed permissions and cannot be deleted. |
| 3 | `/roles`, `p4-role-manager` | Attempt to add `billing.manage` to a role. The server refuses; reload confirms no grant. Owner may add a held grant to a disposable role and then restore it. |
| 4 | `/users`, `p4-delegator` | Assign a role containing only grants the actor holds: succeeds. Assign one containing `billing.manage`: refused with no new assignment. Self-assignment and protected-role assignment remain refused. |
| 5 | Invitations, `p4-inviter` | Invite with a basic custom role: succeeds. Invite with billing-manager role: refused. Revoke the basic invitation afterward. |
| 6 | Invitation acceptance, QA owner | Create an invitation, then remove/suspend the inviter or deactivate its account before acceptance. Acceptance must fail, including for a role with no **active** grants. Restore the QA state afterward. This covers the Phase 6 inactive-actor correction. |
| 7 | Roles containing an inactive permission row, QA owner | Assign such a role to a member or invitation. It succeeds if all **active** grants are held by the actor; the inactive permission gives no effective access. A separate active grant the actor lacks still blocks assignment. Use only a disposable QA role/permission state. |
| 8 | Open member browser session | While on an authorized page, remove its grant in another QA session and trigger or wait for permission refresh. During refresh the old nav/action must disappear or show loading; after refresh direct route and API deny. If the notification is missed, reload and confirm API denial. |
| 8a | Same browser, different QA user | Sign out of a privileged QA account, then sign in as a less privileged account in the same company. No old permission, nav item, task widget or cached data appears during the transition; direct APIs use the new account's rights. |
| 9 | `/billing`, `/modules`, view-only, manage-only, no-billing | Reads require `billing.view`; checkout/cancel/renew require `billing.manage`; no-billing direct URL and API deny; manage-only does not fetch payment history. Cross-company billing grants do not transfer. |
| 10 | `/company-details`, details-view and update-only | Full GET needs `company.settings.view`. Update-only direct page/GET denies. A direct authorized PATCH returns minimal `{id, name}` to update-only; no profile fields leak. |
| 11 | `/projects/my-tasks`, `/projects/tasks/<id>`, `p4-pm-member` | Own-task list and details show only assigned/authorized tasks. A task from Beta or another member's inaccessible scope is denied by direct URL/API. |
| 12 | Project Management module | Disable the QA module and retry a previously allowed Project Management API URL. Server denies; nav/widget disappear after refresh. Re-enable and restore QA state. |
| 13 | HRMS own/team/company QA personas | Directory, attendance and leave endpoints return only own, direct-report or company scope as granted. Cross-company employee/department IDs are rejected. Direct API denies when the HRMS module is unavailable. |
| 14 | HRMS action-only and manage-only personas | Check-in/out work independently without history-read access; manage-only operations do not imply unrelated employee read. Unrelated direct API reads deny. |
| 15 | Role permission matrix, owner | Own/team/company/legacy scopes remain distinct; saving visible edits preserves unavailable-module grants and existing inactive grants. An inactive permission cannot be newly selected. |
| 16 | Phase 3C QA seed, disposable HRMS database only | Rerun the guarded seed on the same day and after a prior-day synthetic Ace open attendance sample. It must not fail with `hrms_attendance_one_open_per_employee`; only that older synthetic sample is closed before today's sample. Do not run against persistent data. |
| 17 | QA migration/readiness gate | On a disposable database, follow the staged Phase 4 flow and run `& .\.venv\Scripts\python.exe backend\manage.py verify_billing_authorization` with QA settings. Ready state exits 0. An intentionally missing protected billing grant or legacy transition must block the gate; restore QA state. |
| 18 | QA rollback rehearsal | On a separately disposable QA database with reviewed role state, inspect migration 0006/0007 effects and reverse order as documented in the Phase 4 report, section 11. Confirm unrelated role grants survive and billing readiness fails until forward migration is reapplied. Never rehearse rollback on persistent data without approval. |

## Outstanding security and release evidence

- **Delegation concurrency: NOT TESTED under contention.** Source locks actor membership and held roles, but the historical tests were sequential. A threaded grant-versus-revocation check on disposable PostgreSQL, including status changes and role permission changes, is still required before a concurrency assurance claim. Deadlock recovery/retry is not implemented; an aborted transaction must leave no unauthorized grant.
- **Persistent protected-role comparison: BLOCKED pending explicit approval for persistent database access.** `backend/apps/authorization/management/commands/compare_protected_role_policy.py` performs a read-only exact comparison with policy without the locks or mutations of the sync command. It was not executed. After approval, run `manage.py compare_protected_role_policy` against the explicitly verified persistent target under a server-enforced read-only session; record output and resolve mismatches through a separately approved change. Do not infer persistent role state from synthetic QA results.
- **Persistent migration, permission sync, grant changes and deployment: BLOCKED pending separate approval.** Review the persistent comparison, a backup, migration 0006/0007 ordering, legacy slug collisions, per-company protected-role provisioning, and existing ADMIN memberships before any write.
- **Release entrypoint: NOT VERIFIED in a real deployment.** `scripts/deploy/release.sh` enforces migrate → read-only billing verification → app start when used, but no deployment configuration in this repository invokes it automatically. The actual external service start command must be reviewed and approved. A failed gate must prevent traffic to new billing guards.
- **Automated regression: NOT TESTED for current uncommitted Phase 5/6 source.** Historical 742-test Phase 4 run is historical only; the new focused tests are written but unexecuted. The two ClamAV integrations remain environment-gated. If the user elects to run the unified suite, use `docs/testing.md` with QA settings and a disposable database; do not use the persistent database.
- **Notification timing:** a missed permission-change event can leave old navigation visible until reload. Backend direct API authorization remains authoritative. Test revocation both with an event and after reload.
- **Legacy compatibility:** newly created legacy ADMIN memberships do not receive billing automatically; grant a billing role explicitly and verify readiness. Pre-existing reserved-slug collisions block migration 0007. No runtime role-name fallback was restored.

The overall checklist is **USER-CONFIRMED PASS**; individual rows have no separately recorded outcomes. A manual pass alone does not clear the separate automated, persistent and deployment gates or justify a production-readiness claim.
