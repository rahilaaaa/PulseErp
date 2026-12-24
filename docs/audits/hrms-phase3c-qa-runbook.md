# HRMS Phase 3C — Isolated QA Runbook and Manual Acceptance Record

Written for: the person who sets up the QA environment and runs the manual browser pass.

## 0. Status

- **Previously tested version (before the refinements in section 6): manual browser acceptance PASSED, confirmed by the user (overall).** The author did not perform or observe that pass, and no per-row evidence was supplied. That confirmation applies only to the scenarios that were not affected by the refinements (section 5).
- **Current version (refinements implemented):** manual acceptance passed, confirmed by the user, for the affected scenarios in section 5 and the new checks in section 6. Per-row evidence was not supplied, so the result is recorded as overall confirmation.
- Commit gate: cleared by the user's acceptance. Commit and QA cleanup were performed after it (see the Phase 3C report, section 17). Nothing was pushed.

## 1. Isolation guarantees

- QA database: `pulse_qa_hrms_phase3c` on the local PostgreSQL server. The name must match `pulse_qa_<lowercase suffix>`. It must differ from the persistent database named in the root `.env`. The scripts check both conditions before any database operation.
- Settings: `scripts/qa/hrms-phase3c/qa_settings.py`, used only with `DJANGO_SETTINGS_MODULE=qa_settings`. It overrides `DATABASES` after the root `.env` is loaded. The shell cannot redirect the database any other way, because `config/settings.py` loads `.env` with `override=True`.
- Email goes to the console backend. Celery runs eagerly with an in-memory broker.
- The persistent database is never inspected, migrated, synchronized or modified by these scripts.
- Credentials: no password is stored in the repository. The seed reads `PULSE_QA_PASSWORD` from the environment. Choose a value of 12 or more characters for your session.

## 2. Repository tooling

All QA tooling is under `scripts/qa/hrms-phase3c/`:

| File | Purpose | Writes to |
|---|---|---|
| `qa_guard.py` | Name validation and the persistent-name comparison, shared by the other scripts | nothing |
| `qa_settings.py` | Django settings for the QA database | nothing |
| `create_qa_db.py` | Creates the QA database if it does not exist | QA database only |
| `seed_qa.py` | Idempotent synthetic seed (companies, accounts, grants, employees, sample data) | QA database only |
| `probe_api.py` | Read-only GET probe of every QA account | nothing |
| `drop_qa_db.py` | Drops the QA database after an exact name confirmation | QA database only |

Shell variables used by every step (PowerShell; replace the `<REPO>` placeholder with your repository root):

```powershell
$env:PULSE_QA_DATABASE_NAME = "pulse_qa_hrms_phase3c"
$env:PULSE_QA_CONFIRM_DATABASE = "pulse_qa_hrms_phase3c"
$env:PULSE_QA_PASSWORD = "<your 12+ character QA password>"
$env:DJANGO_SETTINGS_MODULE = "qa_settings"
$env:PYTHONPATH = "<REPO>\scripts\qa\hrms-phase3c;<REPO>\backend"
```

## 3. Set up the environment (from scratch)

Run from the repository root.

1. Create the database:

   ```powershell
   .\.venv\Scripts\python.exe scripts\qa\hrms-phase3c\create_qa_db.py
   ```

2. Migrate and register permissions (QA database only, guarded by `qa_settings`):

   ```powershell
   cd backend
   ..\.venv\Scripts\python.exe manage.py migrate --noinput
   ..\.venv\Scripts\python.exe manage.py seed_core_permissions
   ..\.venv\Scripts\python.exe manage.py sync_plugin_permissions
   ```

3. Seed the synthetic data:

   ```powershell
   ..\.venv\Scripts\python.exe manage.py shell -c "exec(open('../scripts/qa/hrms-phase3c/seed_qa.py', encoding='utf-8').read())"
   ```

   Expected output: `SEEDED {'database': 'pulse_qa_hrms_phase3c', 'companies': 2, 'qa_users': 20, 'employees': 19}`.
   The seed can be run again on the same database. It updates the accounts and grants in place.

## 4. Start the servers

Use two terminals. Both must use `localhost`, not `127.0.0.1`: refresh cookies are host-scoped, so a browser on `localhost:5180` cannot send them to `127.0.0.1:8100`.

Terminal 1, backend:

```powershell
cd <REPO>\backend
$env:PULSE_QA_DATABASE_NAME = "pulse_qa_hrms_phase3c"
$env:DJANGO_SETTINGS_MODULE = "qa_settings"
$env:PYTHONPATH = "<REPO>\scripts\qa\hrms-phase3c;<REPO>\backend"
..\.venv\Scripts\python.exe manage.py runserver localhost:8100 --noreload
```

Terminal 2, frontend:

```powershell
cd <REPO>\frontend
$env:VITE_API_BASE_URL = "http://localhost:8100/api"
npm run dev -- --port 5180 --strictPort
```

URLs:

- Application: `http://localhost:5180`
- QA API: `http://localhost:8100/api/`

Health checks: `POST http://localhost:8100/api/accounts/login/` without a CSRF token returns 403 (the server is up). `http://localhost:5180/` returns 200.

## 5. Accounts, scenarios and status

Password: the value you set in `PULSE_QA_PASSWORD`. Emails are `<account>@qa.invalid`. Companies: **QA Acme** (HRMS and Project Management) and **QA Beta** (HRMS).

"Status, previous version" is the user-confirmed manual result for the version before the refinements. "Status, current version" is what must be verified now. `Unchanged` means the scenario does not touch the refined code; the previous result still applies. `NOT RUN` means it must be verified (none remain).

| # | Scenario | Account | Sidebar (HRMS) | Accessible | Denied | Status, previous version | Status, current version |
|---|---|---|---|---|---|---|---|
| 1 | Own-only employee | `qa-own-employee` | My Attendance, My Leave | own pages | `/hrms/employees`, `/hrms/attendance/manage` | PASS (user-confirmed) | Unchanged |
| 2 | Own-only attendance | `qa-own-attendance` | My Attendance | `/hrms/attendance` (own history, no check-in or check-out buttons) | `/hrms/attendance/manage` | PASS (user-confirmed) | PASS (user-confirmed PASS (manual acceptance, current version)) (My Attendance page rewritten) |
| 3 | Own-only leave | `qa-own-leave` | My Leave | `/hrms/leave` | `/hrms/leave/request`, `/hrms/leave/approvals` | PASS (user-confirmed) | Unchanged |
| 4 | Team-only reader | `qa-team-lead` | Employees, Attendance Management, Leave & Holidays | directory shows Olu, Ina, Mia | `/hrms/attendance`, `/hrms/leave`, Add employee | PASS (user-confirmed) | PASS (user-confirmed PASS (manual acceptance, current version)) (directory and options loading changed) |
| 5 | Company-wide reader without management | `qa-company-reader` | Employees, Attendance Management, Leave & Holidays | directory shows 17 people | Add employee, Edit, approve | PASS (user-confirmed) | PASS (user-confirmed PASS (manual acceptance, current version)) (directory loading changed) |
| 6 | Request-only | `qa-request-only` | Request Leave | `/hrms/leave/request` | `/hrms/employees`, `/hrms/leave` | PASS (user-confirmed) | Unchanged |
| 7 | Decision-only | `qa-decision-only` | Leave Approvals | pending list shows only Rita Requester | `/hrms/employees`, `/hrms/leave` | PASS (user-confirmed) | Unchanged |
| 8 | Authorized management | `qa-hr-manager` | Employees, Attendance Management, Leave & Holidays, Leave Approvals | directory 17 people; Add, Edit, department and designation controls | `/hrms/attendance`, `/hrms/leave/request` | PASS (user-confirmed) | PASS (user-confirmed PASS (manual acceptance, current version)) (employee form now uses management options) |
| 9 | Legacy-only | `qa-legacy-only` | My Attendance, My Leave, Employees, Attendance Management, Leave & Holidays | all five | `/hrms/leave/approvals`, `/hrms/leave/request` | PASS (user-confirmed) | Unchanged for navigation; PASS (user-confirmed PASS (manual acceptance, current version)) for the attendance page (My Attendance rewritten) |
| 10 | Mixed legacy and new | `qa-mixed` | as scenario 9 | all five | `/hrms/leave/approvals` | PASS (user-confirmed) | Unchanged |
| 11 | Legacy owner | `qa-legacy-owner` | all HRMS entries except Request Leave, plus Approvals and Project Management | all | none | PASS (user-confirmed) | PASS (user-confirmed PASS (manual acceptance, current version)) (employee form and profile edit changed) |
| 12 | Multiple custom roles | `qa-multi-role` | My Attendance, Attendance Management | own history; empty team list | `/hrms/employees`, `/hrms/leave` | PASS (user-confirmed) | PASS (user-confirmed PASS (manual acceptance, current version)) (My Attendance page rewritten) |
| 13 | Missing employee mapping | `qa-missing-mapping` | My Leave | My Leave shows the no-record message | `/hrms/attendance`, `/hrms/employees` | PASS (user-confirmed) | Unchanged |
| 14 | Inactive mapping | `qa-inactive-mapping` | My Attendance | page shows the no-employee-record message (`attendance/me/` returns 404) | `/hrms/leave`, `/hrms/employees` | PASS (user-confirmed) | PASS (user-confirmed PASS (manual acceptance, current version)) (My Attendance page rewritten) |
| 15 | Company switching | `qa-switch-user` | Acme: My Leave; Beta: Employees | Beta directory shows Sam Switch and Bea Colleague | Acme `/hrms/employees` | PASS (user-confirmed) | PASS (user-confirmed PASS (manual acceptance, current version)) (directory loading changed) |

Additional manual checks:

| Check | Account | Status, previous version | Status, current version |
|---|---|---|---|
| Permission revocation during a session (remove `leave.view_own` from role `qa-revocable` while the page is open) | `qa-revocable`, changed by `qa-legacy-owner` | PASS (user-confirmed) | Unchanged |
| Module disablement (disable HRMS in QA Acme; re-enable afterwards) | `qa-legacy-owner` | PASS (user-confirmed) | Unchanged |
| Project Management navigation unchanged | `qa-legacy-owner` | PASS (user-confirmed) | Unchanged |
| Responsive layout and keyboard focus on the request form | any | PASS (user-confirmed) | Unchanged for the request form; PASS (user-confirmed PASS (manual acceptance, current version)) for the new attendance buttons and the employee form at narrow widths |

## 6. New checks for the refinements (manual acceptance passed, user-confirmed)

### 6.1 Manage-only employee creation (`qa-manage-only`, Max Manage)

Expected: the sidebar shows only Employees & Organization. `/hrms/employees` shows the **Add employee** button and a message that the directory needs read access. The directory table is absent. The network panel shows `GET plugins/hrms/management-options/` with status 200 and no `GET plugins/hrms/employees/`.

1. Click Add employee. The Department, Designation and Reporting manager dropdowns list only active departments and designations, and every active employee as a manager.
2. Enter a new employee number, first name, joining date, and choose a department, a designation and a manager. Save. Expected: the dialog closes and no error appears. The directory stays hidden.
3. Enter an employee number that already exists (for example `QA-001`). Expected: a readable error from the server; no record is created.
4. `/hrms/attendance`, `/hrms/leave` and `/hrms/attendance/manage` are denied.

### 6.2 Action-only My Attendance (`qa-action-attendance`, Ace Action)

Expected: the sidebar shows My Attendance. `/hrms/attendance` shows the **Check in** and **Check out** buttons, both enabled, and a notice that attendance history is not part of the access. No history table and no "Latest attendance" card appear. The network panel shows no `plugins/hrms/attendance/me/` and no `plugins/hrms/attendance/` request.

Ace already has an open record for today in the seed, so **Check out** should succeed first. Then **Check in** should succeed. A rejected action shows the server's message. Each success shows "Checked in at …" or "Checked out at …".

### 6.3 Independent controls on the Overview page

Open `/hrms` as `qa-action-attendance`. The Overview shows the attendance action buttons according to the backend's `can_check_in` and `can_check_out` values, and it makes no attendance-history request.

### 6.4 My Attendance for users with history (scenarios 2, 12, 14)

- Scenario 2 (`qa-own-attendance`, Ava): history shows today's record. No check-in or check-out button, because Ava has no action grant.
- Scenario 12 (`qa-multi-role`, Mia): history shows Mia's own record. No action buttons.
- Scenario 14 (`qa-inactive-mapping`, Ivy): the page shows the "No employee record is linked" message, because the inactive mapping returns 404 on `attendance/me/`. No action buttons.

### 6.5 Employee editing keeps saved lookups (scenario 8 and 11)

1. As `qa-hr-manager` (Hana), open Edit for `QA-003` (Ina Former, inactive). Department Engineering is active and manager Tara Lead is active. Save without changing them. Expected: the values stay and nothing is cleared.
2. Open the profile of `QA-002` (Olu Employee) and choose Edit. Expected: department Engineering, designation Engineer and manager Tara Lead are preselected, and saving keeps them.

### 6.6 Team and company readers (scenarios 4, 5, 15)

- Scenario 4 (`qa-team-lead`): directory shows three rows. No Add employee button.
- Scenario 5 (`qa-company-reader`): directory shows 17 rows. No Add employee button.
- Scenario 15 (`qa-switch-user`): in QA Beta the directory shows exactly two rows. After switching back to QA Acme, the directory shows only the Acme rows.

## 7. Result record

Record one line per row in sections 5 and 6. Use `PASS`, `FAIL` (with a note and a screenshot path) or `NOT RUN`. Do not mark a row PASS without evidence.

| Row | Tester | Date | Result | Notes |
|---|---|---|---|---|
| 2 | | | PASS (user-confirmed, overall) | |
| 4 | | | PASS (user-confirmed, overall) | |
| 5 | | | PASS (user-confirmed, overall) | |
| 8 | | | PASS (user-confirmed, overall) | |
| 9 (attendance page) | | | PASS (user-confirmed, overall) | |
| 11 | | | PASS (user-confirmed, overall) | |
| 12 | | | PASS (user-confirmed, overall) | |
| 14 | | | PASS (user-confirmed, overall) | |
| 15 | | | PASS (user-confirmed, overall) | |
| 6.1 Manage-only employee creation | | | PASS (user-confirmed, overall) | |
| 6.2 Action-only My Attendance | | | PASS (user-confirmed, overall) | |
| 6.3 Overview controls | | | PASS (user-confirmed, overall) | |
| 6.4 My Attendance history | | | PASS (user-confirmed, overall) | |
| 6.5 Employee editing keeps lookups | | | PASS (user-confirmed, overall) | |
| 6.6 Team and company readers | | | PASS (user-confirmed, overall) | |

## 8. Automated verification (repeatable)

Focused backend tests (creates and drops `test_pulse_qa_hrms_phase3c`, never the persistent database):

```powershell
cd <REPO>\backend
..\.venv\Scripts\python.exe manage.py test apps.company_modules.tests.test_hrms_phase3c_refinements --noinput
```

Frontend (from `frontend`):

```powershell
node tests/navigation-access.test.cjs
node tests/hrms-access-scenarios.test.cjs
node tests/hrms-attendance-controls.test.cjs
npx tsc -b
npm run build
npx oxlint src
```

Read-only API probe (requires the QA backend running on port 8100):

```powershell
cd <REPO>
.\.venv\Scripts\python.exe -I scripts\qa\hrms-phase3c\probe_api.py
```

## 9. Cleanup (performed after acceptance)

1. Stop the servers. Find the process IDs for ports 8100 and 5180 and stop only those:

   ```powershell
   netstat -ano | findstr ":8100 :5180" | findstr LISTENING
   taskkill /PID <pid> /F
   ```

2. Drop the QA database. The script refuses any name that is not `pulse_qa_*`, refuses the persistent name, and requires the exact name as confirmation:

   ```powershell
   $env:PULSE_QA_DATABASE_NAME = "pulse_qa_hrms_phase3c"
   .\.venv\Scripts\python.exe scripts\qa\hrms-phase3c\drop_qa_db.py --confirm pulse_qa_hrms_phase3c
   ```

3. Clear the browser profile data for `localhost:5180` and log out of the QA accounts.

## 10. Limitations

- Browser acceptance for the refined scenarios was not performed by the author. It is recorded as user-confirmed, overall, without per-row evidence.
- Action-only attendance is reachable from the sidebar now. Check-in and check-out are also available on the Overview page.
- Report section 15 records the refinements that were verified only by automated tests or code reading.
