# Remaining verification runbook

All commands below are **for the user to run**. Codex has not executed them. Run from the repository root in PowerShell unless a step says otherwise. Record command, date, database name, exit code, output summary and any skips. Stop on a failure; do not promote a failed gate to a pass.

## 1. Prepare a disposable PostgreSQL target

Use an unused name and the repository QA guard. This creates a database and runs migrations **only** on that disposable target. The QA password is synthetic; keep it out of the repository and logs.

```powershell
$env:PULSE_QA_DATABASE_NAME = 'pulse_qa_auth_final'
$env:PULSE_QA_CONFIRM_DATABASE = 'pulse_qa_auth_final'
$env:DJANGO_SETTINGS_MODULE = 'qa_settings'
$env:PYTHONPATH = "$PWD\scripts\qa\hrms-phase3c;$PWD\backend"
$env:PULSE_QA_PASSWORD = Read-Host 'QA-only password (12+ characters)'
$py = (Resolve-Path '.\.venv\Scripts\python.exe').Path
& $py scripts\qa\hrms-phase3c\create_qa_db.py
& $py backend\manage.py migrate --noinput
```

The QA settings reject names outside `pulse_qa_*` and compare the name with the persistent `.env` value. Verify the selected name before each command. Do not use `config.settings` for these checks.

## 2. Automated authorization and integration regression

These commands use the disposable QA settings. Django creates a separate `test_pulse_qa_auth_final` database for tests. Run the focused security cases first, then the unified suite once. `makemigrations --check --dry-run` inspects source and schema state; it does not create a migration file.

```powershell
Push-Location backend
& $py manage.py check
& $py manage.py makemigrations --check --dry-run
& $py manage.py test apps.authorization.tests.test_permission_presentation apps.authorization.tests.test_role_permission_services apps.authorization.tests.test_missing_actor_and_delegation apps.authorization.tests.test_delegation_concurrency apps.authorization.tests.test_billing_grants apps.billing.tests.test_billing_permissions apps.companies.test_profile_authorization --noinput -v 2
& $py manage.py test . pulse_plugin_project_management.tests --noinput -v 2
Pop-Location
```

The historical 742-test Phase 4 run is not evidence for current source. Check the runner's final failures/errors/skips, not incidental `FAIL:` text emitted by negative-path fixtures. Malware scanning and its ClamAV integration cases were removed from Project Management on the `ui-organise` branch.

For the frontend, from the repository root (without changing the QA database):

```powershell
Push-Location frontend
npx tsc -b
npm run build
node tests/navigation-access.test.cjs
node tests/hrms-access-scenarios.test.cjs
node tests/hrms-attendance-controls.test.cjs
node tests/core-authorization-access.test.cjs
node tests/role-edit-rules.test.cjs
node tests/appearance.test.cjs
Pop-Location
```

These six Node files were present during closure review. If one is absent when you run this, record the source change and do not infer a pass.

## 3. Delegation concurrency

The focused command above includes `apps.authorization.tests.test_delegation_concurrency`. It uses `TransactionTestCase` and two PostgreSQL connections. The tests hold a membership or role lock while a grant starts, then commit revocation and require the grant to be refused with no new role permission. Run it alone again if the unified suite fails or times out in this area:

```powershell
Push-Location backend
& $py manage.py test apps.authorization.tests.test_delegation_concurrency --noinput -v 2
Pop-Location
```

Record both contention cases separately. This covers membership suspension and held-role permission removal. It does not establish every possible role-deletion/status writer uses the same lock order; deadlock recovery and retries remain unimplemented. Any unexplained grant or timeout is a security failure to investigate before release.

## 4. Migration gate and rollback on disposable QA databases

Use a **separate unused** database for the gate script because it deliberately migrates backward and changes fixtures. The script asserts the exact QA name, rejects the Phase 4 browser database, and records eight gate outcomes.

```powershell
$env:PULSE_QA_DATABASE_NAME = 'pulse_qa_auth_gate'
$env:PULSE_QA_CONFIRM_DATABASE = 'pulse_qa_auth_gate'
& $py scripts\qa\hrms-phase3c\create_qa_db.py
& $py backend\manage.py shell -c "exec(open('scripts/qa/phase4-core/gate_scenarios.py').read())"
& $py backend\manage.py verify_billing_authorization
```

Require `SUMMARY` with zero failures and a final successful billing verification. This checks failure of unprovisioned migration, recovery, missing protected grant, incomplete legacy transition, missing billing row, inactive billing row, and restoration. For reverse-migration behavior, the focused `test_billing_grants` cases above inspect preservation of unrelated grants and assignments. For an end-to-end rollback rehearsal, create another unused QA database. Run the staged setup below, record role/grant counts before and after reversal, and compare with `scripts/qa/phase4-core/README.md`:

```powershell
$env:PULSE_QA_DATABASE_NAME = 'pulse_qa_auth_rollback'
$env:PULSE_QA_CONFIRM_DATABASE = 'pulse_qa_auth_rollback'
& $py scripts\qa\hrms-phase3c\create_qa_db.py
& $py backend\manage.py migrate authorization 0005_remove_leave_decide_from_department_manager --noinput
& $py backend\manage.py seed_core_permissions
& $py backend\manage.py sync_plugin_permissions
& $py backend\manage.py shell -c "exec(open('scripts/qa/phase4-core/seed_phase4_core.py').read())"
& $py backend\manage.py migrate --noinput
& $py backend\manage.py verify_billing_authorization
$snapshot = "from apps.authorization.models import RolePermission, CompanyRole; from apps.memberships.models import MembershipRole; billing=['billing.view','billing.manage']; print({'legacy_roles': CompanyRole.objects.filter(slug='legacy-billing-administrators').count(), 'legacy_assignments': MembershipRole.objects.filter(role__slug='legacy-billing-administrators').count(), 'protected_billing_grants': RolePermission.objects.filter(role__slug='company-admin', permission__codename__in=billing).count(), 'other_grants': RolePermission.objects.exclude(permission__codename__in=billing).count()})"
& $py backend\manage.py shell -c $snapshot
& $py backend\manage.py migrate authorization 0005_remove_leave_decide_from_department_manager --noinput
& $py backend\manage.py shell -c $snapshot
& $py backend\manage.py migrate --noinput
& $py backend\manage.py verify_billing_authorization
& $py backend\manage.py shell -c $snapshot
```

Compare the three snapshots: the reversed state should have no migration-owned legacy role/assignment and no protected billing grants, while `other_grants` remains unchanged. The final forward state should restore the expected billing counts. If you add QA roles or grants before reversal, inspect their identities separately; these aggregate counts cannot prove every row survived. Do not perform this rehearsal on persistent data.

## 5. Phase 3C seed reproducibility

On a fresh guarded QA database with HRMS migrated and permission rows registered, follow `docs/audits/hrms-phase3c-qa-runbook.md` to seed. Rerun `seed_qa.py` on the same day, then create an **older open Ace sample only in that QA database** and rerun the seed on a later date. The old sample should close, today's open sample should remain, and `hrms_attendance_one_open_per_employee` should not fail. The current change has not been executed. Keep the source of any manually inserted QA row in your evidence; do not use a real employee record.

## 6. Persistent protected-role comparison — separate approval gate

Do this **only after explicit approval for persistent database read access**. The command now requires both an exact expected database name and server-enforced read-only mode. Inspect the actual deployment environment and backup first. In the approved session, set the expected name from your reviewed configuration; do not use a QA name:

```powershell
$env:DJANGO_SETTINGS_MODULE = 'config.settings'
$env:PGOPTIONS = '-c default_transaction_read_only=on'
$expectedPersistentDb = '<reviewed persistent database name>'
& .\.venv\Scripts\python.exe backend\manage.py compare_protected_role_policy --expect-database $expectedPersistentDb
Remove-Item Env:PGOPTIONS
```

The command refuses a database-name mismatch or a session without read-only mode. It compares active core catalog rows and every `company-admin` role's exact grant set with current policy; it performs no sync. Record mismatches as findings. Any repair, role provisioning, permission synchronization or migration needs a **new, separate write approval**.

## 7. Deployment and rollback review — separate approval gate

Before deploying, confirm which external service actually starts Django; this repository contains `scripts/deploy/release.sh` but no deployment configuration that invokes it. Review the exact start command, environment, database identity, backup and restoration method, migration 0006/0007 state, reserved-slug collisions, and per-company protected roles. Compare the persistent roles first under the approved read-only step above. Confirm that new legacy ADMIN memberships receive an explicit billing role where needed.

After separate approval for persistent migrations and deployment, invoke the release entrypoint from a Bash environment with the reviewed interpreter and actual start command:

```bash
PULSE_PYTHON=/absolute/path/to/approved/python scripts/deploy/release.sh <approved application start command and arguments>
```

It runs `migrate --noinput`, then `verify_billing_authorization`, then `exec` of the start command. Check that a failed migration or verifier prevents app startup/traffic. Do not substitute a guessed production command. Capture deployment logs and verify the running revision. For rollback, stop the new code first, restore the reviewed backup if needed, and only then follow the migration reversal sequence in `docs/audits/phase4-core-authorization-implementation.md` section 11 under its own approval. Reversing billing grants while new code serves traffic denies billing to non-owners.

## 8. Cleanup

Keep QA databases until evidence is recorded. Dropping them is destructive and needs exact-name confirmation. After reviewing the resolved path and confirming it is a disposable `pulse_qa_*` target, use the guarded script, one database at a time:

```powershell
$env:PULSE_QA_DATABASE_NAME = 'pulse_qa_auth_gate'
& $py scripts\qa\hrms-phase3c\drop_qa_db.py --confirm pulse_qa_auth_gate
```

Do not reuse this command for a persistent name. Remove QA password and session-only environment variables when finished.
