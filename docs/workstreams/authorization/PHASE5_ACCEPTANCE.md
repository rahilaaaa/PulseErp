# Phase 5 manual acceptance — USER-CONFIRMED PASS (overall)

The user confirmed on 2026-12-23 that Phase 5 manual acceptance passed. No per-row observations were supplied. The checklist below remains for regression use. Its original instructions were written before acceptance.

Phase 5 is **IMPLEMENTED** and **USER-CONFIRMED PASS** overall. These are instructions for future regression use; Codex has not run the app, tests, probes, or a database command.

## Local setup (PowerShell)

Use the disposable Phase 4 QA database if retained and still isolated, or create a fresh `pulse_qa_*` database using [`PHASE4_ACCEPTANCE.md`](PHASE4_ACCEPTANCE.md#isolated-local-setup-powershell). Do not point these commands at the persistent database. Phase 5 adds no migration. From the repository root, in the backend terminal:

```powershell
$env:PULSE_QA_DATABASE_NAME = 'pulse_qa_phase4_core'
$env:PULSE_QA_CONFIRM_DATABASE = 'pulse_qa_phase4_core'
$env:DJANGO_SETTINGS_MODULE = 'qa_settings'
$env:PYTHONPATH = "$PWD\scripts\qa\hrms-phase3c;$PWD\backend"
& .\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8100 --noreload
```

In a second terminal from the repository root:

```powershell
cd frontend
$env:VITE_API_BASE_URL = 'http://localhost:8100/api'
npx vite --host 127.0.0.1 --port 5180 --strictPort
```

Open `http://localhost:5180`. If frontend packages are absent, run `npm install` in `frontend` first. Use the QA-only password from Phase 4. If the database was recreated, run the Phase 4 staged seed and migration commands before starting. For an existing QA database, rerun only `seed_phase4_core.py` if Phase 4 role edits left the personas changed; it requires `PULSE_QA_PASSWORD` and the exact QA confirmation variables. The Phase 3C seed's across-date attendance rerun fix was added later and remains unexecuted in this continuation session.

## QA preparation

- `p4-owner@qa.invalid` in QA Phase4 Alpha: owner, can create roles and Project Management data. Alpha has Project Management installed by the Phase 4 seed.
- `p4-pm-member@qa.invalid` in Alpha: `dashboard.view`, Project Management `tasks.view_own`, and related own-project grants. Use this account to see the assigned-task widget.
- `p4-no-billing@qa.invalid` in Alpha: dashboard without task-view permission. Use it for the negative widget case.
- `p4-role-manager@qa.invalid` in Alpha: role manager without billing grant; use it for a delegation refusal.
- In the QA UI as owner, create a project, add `p4-pm-member` as a project member, and assign that account a task due soon and a second task with a different status. Use the normal Project Management pages. This creates only synthetic QA data.

## Manual scenarios

| # | Page / account | Action | Expected result |
|---|---|---|---|
| 1 | `/dashboard`, `p4-pm-member` | Open Overview after QA tasks are assigned | “My assigned tasks” appears with task counts and up to five linked tasks. Links open `/projects/tasks/<id>` and “View all tasks” opens `/projects/my-tasks`. Counts and task list contain only that account's assignments. |
| 2 | `/dashboard`, `p4-no-billing` | Open Overview | No assigned-task widget and no Project Management task-list request. Other permitted Overview content still works. |
| 3 | `/dashboard`, `p4-pm-member` | In QA, revoke `tasks.view_own` from its role as owner, then refresh the member session | Widget disappears; direct `/projects/my-tasks` and its API deny access. Restore the grant after observing denial. |
| 4 | `/dashboard`, `p4-pm-member` | Disable the QA company's Project Management module, refresh, then re-enable it | Widget disappears while unavailable and returns after re-enable. No stale task list remains visible across the change. |
| 5 | `/dashboard`, an account present in Alpha and Beta | Switch company | Task widget and counts follow the selected company's permissions and module state; Alpha tasks never appear in Beta. |
| 6 | `/roles`, `p4-owner` | Open a custom role's Permissions tab and inspect Project Management task permissions | The matrix has separate `View · Own`, `View · Project`, and `View · Company` columns. Each checkbox has the correct codename in its accessible name. Distinct scopes can be selected independently. |
| 7 | `/roles`, `p4-owner` | Search for nested permissions such as role permissions or project task actions | Resource rows and action columns remain distinct; no checkbox silently replaces another permission. Search filters displayed rows without changing selections. |
| 8 | `/roles`, `p4-owner` | Give a disposable custom role one scoped permission, save, reopen, then select another scope | Saved IDs match the visible checked scopes; reopening shows both. Clear all, save, and verify only editable active grants were removed. Restore or delete the disposable role afterward. |
| 9 | `/roles`, `p4-owner` | Inspect `company-admin`, `legacy-admin`, and `basic-member` | Protected `company-admin` remains read-only. Non-protected system roles permit rename and permission editing if the actor holds those capabilities, but cannot be deleted. Restore edits after the check. |
| 10 | `/roles`, `p4-role-manager` | Try granting `billing.manage` to a role | Backend refuses the grant because the actor lacks it. No role grant is added after reload. |
| 11 | `/roles`, `p4-owner` | Disable a QA module that has an existing role grant, edit an unrelated visible permission, save, then re-enable the module | Hidden module grant remains assigned. The edit does not remove a grant that was unavailable in the catalog view. Restore QA state. |
| 12 | `/roles`, a read-only roles account if available | Open a role | Matrix is visible only with `roles.permissions.view`; checkboxes and Save are unavailable without `roles.permissions.update`. Direct API writes remain denied. |

For HRMS scope labels, optionally use a disposable HRMS-enabled QA company with the Phase 3C personas; `View · Own`, `View · Team`, `View · Company`, and `View · Legacy` must be separate. The legacy tooltip explains its old own/direct-report scope. This is optional if the Phase 3C QA database was cleaned up; the Project Management scope matrix covers the core Phase 5 distinction.

Use browser network tools to confirm the negative request cases in future regression runs. The Phase 5 overall status is **USER-CONFIRMED PASS**; individual rows have no separately recorded outcomes.
