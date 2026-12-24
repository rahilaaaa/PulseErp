# Phase 3B — granular HRMS backend authorization

Implementation against the Phase 1 and Phase 2 baselines and the approved [Phase 3A plan](hrms-granular-authorization-phase3-plan.md). No persistent database was accessed, no migration or permission synchronization was run, no existing role grant was changed, and nothing was pushed. Frontend code was not changed.

## 1. Permission inventory

HRMS catalog: 48 definitions, 25 active, 23 inactive (previously 39 definitions, 16 active).

Added and active (scoped read):

- `hrms.employee.view_own`, `hrms.employee.view_team`, `hrms.employee.view_all`
- `hrms.attendance.view_own`, `hrms.attendance.view_team`, `hrms.attendance.view_all`
- `hrms.leave.view_own`, `hrms.leave.view_team`, `hrms.leave.view_all`

Retained active and relabelled as legacy in catalog descriptions: `hrms.employee.view`, `hrms.attendance.view`, `hrms.leave.view`. They stay in every owner bypass and every role that holds them.

Unchanged: every action permission (`employee.manage`, `attendance.check_in`, `attendance.check_out`, `attendance.manage`, `leave.request`, `leave.decide`, `leave.manage`), the organization permissions, and all 23 inactive placeholders. No new action codename was created. No existing role grant was modified. No new grant was assigned automatically. Protected-role provisioning and the owner bypass are unchanged.

## 2. Read scope semantics

Implemented in `services/scope.py` (`read_employees`). Each resource (employee, attendance, leave) is evaluated independently, and grants combine as a union across every effective role grant.

- **Own**: the employee linked to the actor's active company membership, only if that employee is active. Historical records of that same employee are included. Client-supplied employee IDs are never used as ownership proof. No mapping, or an inactive mapping, produces an empty own scope.
- **Team**: employees whose `reporting_manager` is the actor's active linked employee. Current direct reports only, including inactive reports and their historical records. Recursive reports and department peers are excluded. The actor's own record is excluded unless another grant provides it. Reassignment changes access on the next request.
- **All**: every employee in the active company, including inactive employees and their history. No employee mapping is required. Never crosses companies.
- **Union**: own + team + all, plus the legacy adapter when a legacy permission is held. Querysets use `.distinct()` where joins can duplicate rows.
- **`/me/` endpoints**: strictly personal. They open only for own or legacy view, never for team or all alone (these return 403 for the missing capability). A `self=true` parameter narrows an already authorized scope and never grants access.
- Suspended memberships, inactive companies and missing module entitlement fail the request-level guards before scope evaluation.

## 3. Action target authorization

Read and action authorization are separate. A view grant never authorizes a write, and no manage grant widens a new read scope.

- `employee.manage`: company-wide create, update and link. Service-level checks recheck actor permission, active membership, module availability and company target. Updates and links lock the employee row.
- `attendance.manage`: company-wide correction. The service rechecks the permission and locks the attendance row.
- `attendance.check_in` / `check_out`: own active employee only. The client-supplied employee ID is ignored.
- `leave.request`: the caller's own active employee only, with server-side validation of dates, overlap, balance, leave type and manager.
- `leave.decide`: direct reports, widened to company-wide when `employee.manage` is also held (existing behavior, retained). Self is always excluded. Decisions run inside a transaction with the request row locked and a pending-state check. **Temporary compatibility debt:** the `employee.manage` widening should be replaced by an explicit decision grant after business approval.
- Pending cancellation: request owner with `leave.request`. Approved cancellation: `leave.manage` within the existing actor scope. Locked inside a transaction.
- `leave.manage`: settings and approved-cancellation authority, unchanged.

Service-level checks run for direct calls, so a service caller without the grant is rejected even when the controller would have been bypassed.

## 4. Updated endpoint matrix

Prefix `/api/plugins/hrms/`. Missing capability returns 403. Out-of-scope or nonexistent object identifiers return 404.

| Endpoint | Authorization and scope |
| --- | --- |
| `GET employees/` | any of employee own/team/all/legacy; filtered union before pagination and serialization |
| `GET employees/{id}/` | same union; out-of-scope returns 404 |
| `POST employees/`, `PATCH employees/{id}/`, `eligible-memberships/`, `{id}/link-membership/` | `employee.manage`; company target checked in service; minimal acknowledgment when the caller has no matching read scope |
| `GET employees/me/` | own or legacy view, strictly personal; `PATCH` remains `employee.manage` |
| `GET attendance/` and `attendance/{id}/` | any attendance own/team/all/legacy; out-of-scope returns 404 |
| `GET attendance/summary/` | any attendance read; all counts use the same scoped population |
| `GET attendance/me/` | own or legacy view, active linked employee only |
| `POST attendance/check-in/`, `check-out/` | respective action permission, own employee only; minimal projection when no attendance read |
| `PATCH attendance/{id}/correct/` | `attendance.manage` in service; minimal acknowledgment without matching read scope |
| `GET leave/types/`, `leave/types/{id}/`, `leave/policy/` | any leave read (own/team/all/legacy); writes still `leave.manage` |
| `GET leave/balances/` | any leave read, scope applied before balance generation and filters |
| `GET leave/balances/me/` | own or legacy view, strictly personal |
| `GET leave/requests/` | any leave read; `self=true` only narrows |
| `GET leave/requests/{id}/` | any leave read; out-of-scope returns 404 |
| `POST leave/requests/` | `leave.request`; own employee only; minimal `{id,status}` when no leave read |
| `GET leave/request-options/` | **new**, `leave.request`, see section 6 |
| `GET leave/reporting-managers/` | `leave.request`; active linked employee required |
| `GET leave/requests/summary/` | `leave.decide`; counts over the decision population (self excluded) |
| `GET leave/approvals/`, `leave/approvals/{id}/` | **new**, `leave.decide`; decision population, see section 6 |
| `POST leave/requests/{id}/approve/`, `reject/` | `leave.decide`; decision population rechecked in service; minimal `{id,status}` without a leave read |
| `POST leave/requests/{id}/cancel/` | pending: owner with `leave.request`; approved: `leave.manage` target rule |
| Dashboard | personal widgets need own-capable or legacy view; action-only attendance controls remain; team and HR aggregates use resource-specific scoped sets |
| Departments, designations, holidays | unchanged company-scoped permissions |

## 5. Legacy compatibility behavior

The legacy adapter calls the former evaluator (`authorized_employees`) using the actor's current effective permissions. Behavior for holders of a legacy view permission is preserved:

- Self plus direct reports, including inactive self and report mappings, as before.
- `employee.manage` widens employee and leave reads to company-wide.
- `attendance.manage` widens attendance reads to company-wide.
- Personal endpoints keep their old restrictions.

When legacy and new permissions are both held, the result is the union. A new `view_own` grant never narrows an existing broader legacy grant. Legacy permissions are not translated to `view_all`, not deactivated, and no role grants were migrated. Legacy-only access is checked by the dry-run (section 8).

## 6. Request-only and decision-only API contracts

**`GET /leave/request-options/`** (`hrms.leave.request`; active linked employee required, otherwise 404):

```json
{
  "leave_types": [{"id": 1, "name": "Casual Leave"}],
  "eligibility": {"can_request": true, "allow_half_day": true, "allow_past_requests": false},
  "balances": [{"leave_type": 1, "available_days": "10.00"}]
}
```

- Lists active leave types only. Returns the caller's own available days only. It writes nothing: it does not create balances or policy rows.
- Does not include history, other employees' balances, company-wide records, or policy internals beyond the two flags the form needs.
- Submission still validates dates, overlaps, balances, eligibility and leave type on the server.

**`GET /leave/approvals/`** (paginated) and **`GET /leave/approvals/{id}/`** (`hrms.leave.decide`): decision projection, same decision population as approve, reject and the summary.

```json
{"id": 9, "employee": 4, "employee_name": "Riya Requester", "leave_type": 1,
 "leave_type_name": "Casual Leave", "start_date": "2027-03-01", "end_date": "2027-03-01",
 "duration": "1.00", "is_half_day": false, "reason": "...", "status": "pending",
 "submitted_at": "...", "available_days": "9.00"}
```

- Excludes history, comments, decision-audit internals, and company-wide balances.
- `available_days` is computed per request from the employee's balance. High-volume approval lists should be monitored.

**Mutation responses (intentional contract change).** When the caller lacks a matching read scope for the affected record, these endpoints return a minimal acknowledgment instead of the full record:

| Endpoint | Full response (read-scoped caller) | Minimal response (action-only caller) |
| --- | --- | --- |
| Employee create / update / link | serialized employee | `{"id", "created"}`, `{"id", "updated"}` or `{"id", "linked"}` |
| Attendance check-in / check-out | serialized record | `{"id", "status", "check_in_at"}` or `{"id", "status", "check_out_at"}` |
| Attendance correction | serialized record | `{"id", "corrected": true}` |
| Leave request create | serialized request | `{"id", "status"}` |
| Leave decision / cancel | serialized request | `{"id", "status"}` |

Service validation errors that mention permissions now return 403; all other validation errors stay 400. External clients that relied on full action-only responses need review before rollout.

## 7. Notification security changes

- Leave-submission approver recipients: filtered by the same decision population the approval service uses, plus active membership and HRMS availability. Users holding `leave.decide` who cannot decide this specific request are no longer notified.
- Delayed email (`send_leave_email`): rechecks module availability, active membership, and per-recipient eligibility at send time. A revoked approver receives nothing.
- Approver emails include the reason, because an eligible decision maker needs it to decide. This is not a new exposure.
- Manager FYI emails omit the leave reason and link to the HRMS home page. Requesters and other recipients without the necessary read access receive a generic link to the HRMS home page until Phase 3C adds action-only pages.
- The reporting-manager choice does not grant decision rights; routing still uses the decision population.

## 8. Dry-run command and synthetic output

`python manage.py hrms_scope_impact` (`apps/authorization/management/commands/hrms_scope_impact.py`) is read-only. It iterates active companies and active memberships, and compares **exact identity sets** for each resource:

- `old`: the pre-change evaluator (`authorized_employees`), used as the oracle.
- `adapter`: the current evaluator with new grants removed. Must equal `old`.
- `proposed`: the current evaluator with the actor's full effective grants.

Record sets are computed for the employee, attendance, leave-balance and leave-request models.

Key meanings:

- `unexpected_loss`: employees in `old` but not in `proposed`. Must be 0.
- `proposed_record_loss`: records in `old` but not in `proposed`. Must be 0.
- `unauthorized_expansion`: adapter drift from `old`, employee or record level. Must be 0.
- `unresolved`: resource and record-model pairs where the adapter differs from `old`. Must be 0.
- `proposed_record_expansion`: intentional record expansion from new grants. Reported, not a failure.

It prints aggregate integers only. No names, reasons or record IDs appear in the output.

**How it was executed.** The command was run through Django's test runner on the disposable `test_pulse` database created for the test run, via `call_command`. The shell command `manage.py hrms_scope_impact` was **not** run, because the default alias points at the persistent database configuration. The synthetic scenario is built inside the test: two companies, 12 active memberships, legacy-only roles, legacy plus manage in separate roles, a view_own and view_team union, view_all without a mapping, missing and inactive mappings, and a company without the HRMS module.

Synthetic output from that scenario (`DryRunExactnessTests`):

```json
{"companies_scanned": 2, "memberships_scanned": 12, "legacy_holders": 10,
 "new_scoped_holders": 4, "cross_role_widening": 1, "manage_dependent_widening": 2,
 "missing_mapping": 3, "inactive_mapping": 1, "direct_reports": 4, "module_unavailable": 1,
 "owner_bypass": 0, "unauthorized_expansion": 0, "unexpected_loss": 0, "unresolved": 0,
 "proposed_record_expansion": 26, "proposed_record_loss": 0}
```

Hand check of the scenario: company A has 11 active memberships and company B has 1, for 12 in total. Company B has no HRMS module, so `module_unavailable` is 1. Legacy holders are 9 synthetic memberships plus the HR role from the shared fixture, for 10. New-scope holders are the own+team user, the view_all user, the legacy+view_own user and the manager's view_all grant, for 4. Missing mappings are the HR user, the no-mapping user and the view_all user, for 3.

**Verified properties** (asserted in tests):

- Zero database mutation: a full row-level snapshot of companies, memberships, role rows, permissions, module rows, employees, attendance, leave types, policies, requests and balances is identical before and after two consecutive runs.
- Repeated runs produce identical output.
- Output keys are a fixed allow-list and every value is an integer.
- Exact expected totals for the synthetic scenario (above).
- **Fault injection**: dropping one legacy employee from the proposed scope raises `unexpected_loss` above zero. Adding unauthorized employees to the adapter raises `unauthorized_expansion` above zero. The comparison detects both loss and expansion.

**Limitation of the differential.** The oracle is the old evaluator function kept in the codebase. The command was not run against a checkout of the pre-change commit. That comparison requires the persistent data and is listed in section 17.

## 9. Security test results

New test modules (all pass):

- `apps/company_modules/tests/test_hrms_granular_scopes.py` (6 tests): union semantics, action-only request options, decision-only approvals, command read-only smoke test, direct service action checks, approver notification eligibility.
- `apps/company_modules/tests/test_hrms_scope_acceptance.py` (21 tests):
  - Dry-run: exact synthetic totals, zero mutation, repeatability, fault injection for loss and expansion.
  - API scopes: own is strictly self; team includes inactive reports and excludes self and others; reassignment takes effect on the next request; all includes inactive and unmapped actors and stays tenant-bound; view_all cannot write; cross-company IDs return 404; dashboard team counts use the team population; suspended membership, disabled module and revocation each deny access; `/me/` endpoints never open for team or all alone.
  - Action-only: minimal employee create acknowledgment; minimal check-in projection; request-only leave request with no history; request options require an active linked employee.
  - Response privacy: decision-only approval response is minimal; correction response is minimal for a manage-only actor.
  - Delayed notifications: HR email sent to an eligible approver, then not sent after revocation; manager FYI email omits the reason.
  - Owner bypass keeps full read access when the membership role is owner.

Existing suites that cover the same areas and still pass: concurrent leave decisions and cancellations (`test_hrms_leave_concurrency.py`), leave approval flow, attendance, dashboard, employee management, notifications, and HRMS permission mapping (`apps/authorization/tests/test_hrms_permissions.py`).

Not covered by an automated test in this phase: browser or frontend behavior (Phase 3C), and real ClamAV (skipped, see section 10).

## 10. Exact unified regression totals

Command (run from `backend/`, disposable test database):

`manage.py test apps.authorization.tests apps.company_modules.tests apps.notifications.tests apps.memberships apps.companies apps.platform_admin.tests apps.plugin_manager.tests apps.billing.tests apps.accounts.tests apps.invitations apps.common pulse_plugin_project_management.tests --noinput -v 1`

Full output: [unified test log](hrms-phase3b-unified-test.log).

Result: **648 run, 0 failed, 0 errors, 2 skipped** (627 previous run plus 21 new acceptance tests). The skipped tests are the two ClamAV integration tests; they were not run and are not claimed as passed.

Other checks:

- `manage.py check`: 0 issues.
- `manage.py makemigrations --check --dry-run`: no changes detected.
- Frontend `npm run build` (`tsc -b && vite build`): passed. The frontend code is unchanged in this phase.
- `git diff --check`: clean.
- Skipped tests: the two ClamAV integration tests in `test_malware_scanning.py` and `test_phase6_scenarios.py` require `PULSE_PM_CLAMAV_INTEGRATION=1` and a reachable clamd. They were not run and are not claimed as passed.

## 11. Files changed

Phase 3B backend and plugin:

- `backend/apps/authorization/catalog.py`: nine scoped read definitions and legacy labels.
- `backend/apps/authorization/management/commands/hrms_scope_impact.py` (new): read-only dry-run command.
- `plugins/hrms/src/pulse_plugin_hrms/services/scope.py`: scope evaluator, legacy adapter, decision population, action-scope helper.
- `plugins/hrms/src/pulse_plugin_hrms/services/employees.py`, `attendance.py`, `leave.py`, `dashboard.py`: action rechecks, row locks, decision population, dashboard scoped counts.
- `plugins/hrms/src/pulse_plugin_hrms/controllers/base.py`, `employees.py`, `attendance.py`, `leave.py`, `dashboard.py`: scope-based querysets, request-options and approval endpoints, minimal responses.
- `plugins/hrms/src/pulse_plugin_hrms/urls.py`: new routes.
- `plugins/hrms/src/pulse_plugin_hrms/notifications.py`, `tasks.py`: per-request recipient eligibility and send-time recheck.

Tests:

- `backend/apps/company_modules/tests/test_hrms_granular_scopes.py` (new).
- `backend/apps/company_modules/tests/test_hrms_scope_acceptance.py` (new).
- `backend/apps/company_modules/tests/test_hrms_leave_concurrency.py` (updated for the actor argument, module setup and requester role).

Documentation:

- `docs/audits/hrms-granular-authorization-phase3-plan.md` (Phase 3A).
- `docs/audits/hrms-granular-authorization-phase3b.md` (this report).
- `docs/audits/hrms-phase3b-unified-test.log` (complete output of the run in section 10).

Not part of this change, left unstaged: `frontend/src/app/layouts/DashboardLayout.tsx`, `frontend/src/app/layouts/SidebarGroup.tsx`, `frontend/src/features/project-management/pages/ProjectDetailsPage.tsx`, `docs/audits/permission-navigation-audit.md`, `docs/design-system/`.

## 12. Trimmed-response compatibility audit

Every frontend caller of an affected mutation was checked against the minimal responses in section 6:

| Caller | Use of response | Result |
| --- | --- | --- |
| `EmployeesPage` `createEmployee` | not used; list reloads | compatible |
| `EmployeeProfilePage` `updateEmployee` | `setEmployee(updated)` replaces the employee state | **fragile**, see limitations |
| `HrAttendancePage` `correctAttendance` | success message only | compatible |
| `HrLeaveApprovalsPage` `decideLeaveRequest` | not used; `load()` runs after success | compatible |
| `LeavePage` `createLeaveRequest` | not used; `load()` runs after success | compatible |
| `LeavePage` `cancelLeaveRequest` | not used; `.then(load)` | compatible |
| `HrmsDashboardPage` `checkIn` / `checkOut` | not used; revision counter bumped | compatible |

Only the employee profile update relies on the body. Its trimmed branch is reachable only for a caller who can manage employees without any read scope, and that caller cannot load the profile page in the first place (the page loads the employee with a read request that would return 403). Phase 3C should refetch after update instead.

## 13. Known limitations

- Own-scope and team-scope legacy behavior (inactive mappings, manage-dependent widening) is retained by design. It is a compatibility debt, not a target policy.
- `leave.decide` still widens to company-wide decisions when `employee.manage` is held. This is documented compatibility debt pending an explicit decision grant.
- Existing GET endpoints still create missing leave balances and policy rows (read-side effects). Phase 3B preserves this behavior and does not refactor it. New endpoints do not write.
- Leave type detail still reveals inactive types to authorized leave readers, matching legacy behavior.
- The dry-run differential compares against the retained old evaluator, not against a checkout of the pre-change commit. Running the command against real data requires the approved read-only setup (section 17).
- `available_days` on the approval projection costs one balance computation per request.
- Mutation responses are trimmed for callers without a matching read scope. External clients that depended on full action-only responses need review.
- The employee profile page replaces its state with the update response (see section 12).
- No rollout switch, grant migration, or transition ledger was introduced.
- Real ClamAV integration remains unverified.

## 14. Deviations from the approved plan

- The dry-run was executed through the disposable test database via `call_command`, not as a standalone shell command. This avoids the default alias, which points at the persistent database configuration.
- The owner-bypass test seeds the HRMS catalog rows directly, because the disposable test database does not run plugin registration. Production relies on plugin registration.
- Approver emails include the leave reason. This follows the rule that eligible decision makers need the reason.
- The request-options endpoint includes per-type available days. The approved brief allows this for the form.
- The dry-run "unexpected loss" was first implemented against the adapter, which made it trivially zero. It was corrected to compare against the proposed scope, and fault-injection tests were added to prove it detects loss.

## 15. Rollback

Roll back the Phase 3B deployment as a unit. Keep the three legacy permission rows and all existing grants. If the nine new catalog rows have been registered in an environment, leave them active until new grants are reviewed. Do not delete grants or run a broad role sync. There is no schema rollback: no migration was added.

## 16. Phase 3C frontend integration plan

Phase 3C will not start until this report is accepted. The items below are the frontend work required by the backend contracts above.

**Navigation and route descriptors** (`frontend/src/app/navigation/access.ts`, `App.tsx`):

- My Attendance and My Leave: own or legacy view. Keep calling `/me/` and `self=true` sources. A team or all grant never turns them into company pages.
- Employee directory, Attendance Management and Leave Management: team, all or legacy view. Show write controls only for the matching action grant.
- Approvals: `leave.decide`. Use `GET leave/approvals/` for the list and `GET leave/approvals/{id}/` for detail, plus `GET leave/requests/summary/` for counts. Stop calling `leave/requests/` and the balances endpoints from this page, which both require leave read today.
- Request Leave: new route guarded by `leave.request` and HRMS availability. Use `GET leave/request-options/` for types, eligibility and own balances, `GET leave/reporting-managers/` for the manager list, and `POST leave/requests/` to submit. Remove the current dependencies on `employees/me/` and `balances/me/` for this page.
- Overview: check-in and check-out stay available to action-only users. Personal widgets follow the dashboard's own-or-legacy gating.

**Fetch gating** (current dependencies from the approved plan):

- `EmployeesPage`: fetch `eligible-memberships/` only with `employee.manage`. Fetch the directory only with team, all or legacy view.
- `EmployeeProfilePage`: after update, refetch the employee instead of replacing state with the PATCH response. Fetch the full employee list only when the form needs it.
- `LeavePage`: fetch leave types, balances and requests only for read-capable users. Use request-options for the request-only path.
- `HrLeaveApprovalsPage`: use the decision-only endpoints above.

**Response handling**: treat mutation responses as acknowledgments. Refetch the affected list or detail after each mutation. The current leave decision, cancel and check-in flows already reload or refresh this way.

**Error handling**: show 403 as a missing-capability message and 404 as "not found or not visible" on detail routes.

**Testing for Phase 3C**: descriptor tests in `frontend/tests/navigation-access.test.cjs`, production build and lint, direct-URL and navigation checks per capability combination, and browser checks for revocation and company switching. Run the unified backend suite again only if backend code changes.

**Open questions for Phase 3C**: whether team-only readers see attendance management read-only, and whether legacy readers keep the directory exactly as today.

## 17. Persistent database inspection requirements

Before any real-data assessment:

1. Obtain separate approval for a read-only database role with `SELECT` only.
2. Confirm the database alias, the backup policy and the connection-string handling. Do not print the connection string.
3. Run the SQL inspection template from the Phase 3A plan first to confirm grant distribution. It is unexecuted and must be checked against the live schema.
4. Run `manage.py hrms_scope_impact` only under that approved read-only connection, and only after the disposable results above are accepted.
5. Expected output: aggregates only. Zero `unexpected_loss`, zero `proposed_record_loss`, zero `unauthorized_expansion` and zero `unresolved` are required before cutover.
6. Do not run migrations, `sync_system_role_permissions`, plugin registration or any grant change against the persistent database as part of this assessment.
