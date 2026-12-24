# Phase 4 manual acceptance — USER-CONFIRMED PASS (overall)

The user confirmed on 2026-12-23 that Phase 4 manual acceptance passed. No per-row observations were supplied. The checklist below is retained as the tested scope and for future regression runs; its original instructions were written before acceptance.

Use this with the full 27-row checklist in [`phase4-core-authorization-implementation.md`](../../audits/phase4-core-authorization-implementation.md#7-browser-acceptance-checklist-not-run) and the persona table in [`scripts/qa/phase4-core/README.md`](../../../scripts/qa/phase4-core/README.md). Record each row as pass or fail with date, account, selected company, observed response and screenshot or network evidence. Do not mark a row passed from the historical report or source review.

## Isolated local setup (PowerShell)

Use a local PostgreSQL instance and the repository `.venv`. The following commands create and modify **only a disposable QA database**. Review the database name before running them; never point QA settings at the persistent database. The QA scripts require a `pulse_qa_*` name, and the seed requires an exact confirmation. Start from the repository root in PowerShell:

```powershell
$env:PULSE_QA_DATABASE_NAME = 'pulse_qa_phase4_core'
$env:PULSE_QA_CONFIRM_DATABASE = 'pulse_qa_phase4_core'
$env:DJANGO_SETTINGS_MODULE = 'qa_settings'
$env:PYTHONPATH = "$PWD\scripts\qa\hrms-phase3c;$PWD\backend"
$env:PULSE_QA_PASSWORD = Read-Host 'QA-only password (12 or more characters)'
$py = '.\.venv\Scripts\python.exe'
& $py scripts\qa\hrms-phase3c\create_qa_db.py
& $py backend\manage.py migrate authorization 0005_remove_leave_decide_from_department_manager --noinput
& $py backend\manage.py seed_core_permissions
& $py backend\manage.py sync_plugin_permissions
& $py backend\manage.py shell -c "exec(open('scripts/qa/phase4-core/seed_phase4_core.py').read())"
& $py backend\manage.py migrate --noinput
& $py backend\manage.py verify_billing_authorization
```

For a **fresh empty** QA database, this staged sequence creates the synthetic ADMIN memberships before migration 0007 gives them the transition role. The Phase 4 seed provisions the protected company-admin roles. If the QA database already exists, inspect its state before running the staged migration sequence again; use a new disposable `pulse_qa_*` name to reproduce from scratch. The Phase 3C HRMS seed is optional for Phase 4. Its across-date attendance rerun fix was added in Phase 6 but has not been executed in this continuation session. `verify_billing_authorization` is read-only and must report ready before browser work. A gate failure is **BLOCKED**, not a passing scenario.

Start the backend in one terminal with the QA variables above:

```powershell
& .\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8100 --noreload
```

Start the frontend in another terminal from the repository root:

```powershell
cd frontend
$env:VITE_API_BASE_URL = 'http://localhost:8100/api'
npx vite --host 127.0.0.1 --port 5180 --strictPort
```

Open `http://localhost:5180`. Use the `p4-*@qa.invalid` accounts and the QA-only password. No real email or production account is needed. The full checklist names the exact account for each step. If frontend dependencies are absent, run `npm install` in `frontend` before starting Vite. To reset Phase 4 persona assignments after changing them, rerun only `seed_phase4_core.py` with the same QA variables. Keep the password out of screenshots and notes.

## Actions and expected results

| Rows | Pages and actions | Expected / negative authorization result |
|---|---|---|
| 1–8 | `/billing`, `/modules`; owner, view-only, manage-only, no-billing, custom Finance Ops; switch Alpha to Beta | Reads require `billing.view`; checkout/cancel/renew require `billing.manage`; manage-only fetches no history; no-billing direct URL denied with no billing request; Alpha grants do not authorize Beta. |
| 9–10 | `/company-details`; view-only and update-only accounts | View grant opens full profile; update-only direct page open is denied. Direct profile GET without view must be denied. |
| 11–14 | `/roles`; edit `legacy-admin` and `company-admin`; try adding `billing.manage` | Ordinary non-protected system role can be renamed/edited but not deleted. Protected role is read-only. Actor lacking billing.manage cannot grant it; owner can, then restores. |
| 15–17 | `/projects/overview`, `/billing`, company switcher | PM member sees allowed projects only; pre-existing ADMIN has transition billing rights; switching company does not leak Alpha access or data into Beta. |
| 18–25 | `/roles`, `/users`; edit own/other roles, assign/remove roles, self-assign, assign protected role | An actor can grant only permissions they hold. Unheld `billing.manage`, self-assignment and protected-role assignment are refused; held `billing.view` and removal work. Reload to check persisted state; restore changes as specified in the detailed checklist. |
| 26–27 | `/users`; create a basic-role invitation, then a billing-manager invitation | Basic invitation succeeds; unheld billing grant is refused and creates no invitation. Revoke the basic invitation afterward. |

Use browser developer tools to inspect network responses for denied direct URLs and to confirm the manage-only billing page does not request history. A hidden button alone is insufficient evidence for server authorization. The detailed checklist gives individual account names and restore actions.

## Separate evidence and gates

- **Persistent protected-role comparison: BLOCKED.** It needs explicit approval for read-only access to the persistent database. Do not run a persistent migration, role sync, grant change or deployment to satisfy this check.
- **Delegation concurrency: NOT TESTED under contention.** The historical tests exercise revocation then grant sequentially. Report an observed race or unexpected grant as a critical failure; the lock coverage needs Phase 6 review.
- **Deployment gate:** the QA migration and verification commands above exercise the local gate. The historical gate scenarios are in the report; they are historical evidence. `scripts/deploy/release.sh` is for an approved deployment, not this manual browser run.
- **Optional user-run regression:** `docs/testing.md` has the unified backend command. It is not required to start browser acceptance and Codex will not execute it without a request. Its listed count predates Phase 4; the report records a historical 742-test run.

Any future regression failure should be recorded by row number and observed result. The Phase 4 overall status is **USER-CONFIRMED PASS**; individual rows have no separately recorded outcomes.
