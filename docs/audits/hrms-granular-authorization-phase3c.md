# Phase 3C — granular HRMS frontend integration

Integrates the Phase 3B backend contracts (accepted commit `5fa3ae9c8882c5d4e7dda1f3d577dd4a9a75ca0c`) into the existing Pulse frontend. The approved plan is [Phase 3A](hrms-granular-authorization-phase3-plan.md) and the backend contracts are in the [Phase 3B report](hrms-granular-authorization-phase3b.md). No backend code, permission definition, role grant, persistent database record or migration was changed. Nothing was committed or pushed.

## 1. Implemented frontend changes

| Area | Change |
| --- | --- |
| Shared access descriptors (`app/navigation/access.ts`) | Personal entries accept own or legacy view. Management entries accept team, all or legacy view. New **Request Leave** descriptor. New navigation-only `navigationHiddenWhen` rule. |
| Request Leave (new page, `pages/RequestLeavePage.tsx`) | Independent route for `hrms.leave.request` users. Uses `GET leave/request-options/` and `GET leave/reporting-managers/` only. |
| Shared leave form (new, `components/LeaveRequestForm.tsx`) | One form for My Leave and Request Leave. Client-side checks mirror server rules; server errors are shown verbatim. |
| My Leave (`pages/LeavePage.tsx`) | Uses the shared form. Request controls appear only with `hrms.leave.request`. Missing employee record shows a specific message. |
| Leave Approvals (`pages/HrLeaveApprovalsPage.tsx`) | Uses `GET leave/approvals/` (decision projection) and `GET leave/requests/summary/`. No general leave list or per-employee balance requests. Refetches after every decision. |
| Employee directory (`pages/EmployeesPage.tsx`) | Eligible memberships fetched only with `hrms.employee.manage`. Department and designation lookups fetched only with their `.view` grants. Add, edit, department and designation controls only with the matching manage grant. |
| Employee profile (`pages/EmployeeProfilePage.tsx`) | Loads only the detail by default. Form lookups load only when the editor opens with `hrms.employee.manage`. **Compatibility fix:** refetches the authorized detail after a save instead of replacing state with the PATCH response. Handles revocation during refetch. |
| Attendance (`pages/AttendancePage.tsx`) | Missing employee record shows a specific message. Check-in and check-out controls remain gated by action grants. |
| Overview (`pages/HrmsDashboardPage.tsx`) | Profile link requires all or legacy employee read (own-only users have no detail page). Attendance history link uses the backend `can_view` gate only. Request-only users get a Request Leave card. Missing-mapping and empty states use scoped permissions. |
| HRMS layout (`layouts/HrmsLayout.tsx`) | Pages are keyed by company and effective permissions, so any change remounts them and discards data they may no longer show. |
| API and types (`api.ts`, `types.ts`, new `errors.ts`) | `getLeaveRequestOptions`, `getLeaveApprovals`, `LeaveRequestOptions`, `LeaveApprovalItem`, `LeaveApprovalPage`. Shared error-message helper. |
| Routing (`app/App.tsx`) | Route `/hrms/leave/request` guarded by the `request-leave` descriptor. |

Not changed: `app/layouts/DashboardLayout.tsx`, `app/layouts/SidebarGroup.tsx`, `features/project-management/pages/ProjectDetailsPage.tsx` (their pre-existing uncommitted edits are preserved and not part of this phase), `docs/design-system/`, `docs/audits/permission-navigation-audit.md`, and the Project Management navigation and authorization. The sidebar already consumes the shared descriptors, so no edit to those layout files was needed.

## 2. Updated route and permission mapping

Each row is enforced both by the sidebar (`hasAccess`) and by the route guard (`hasRequiredPermissions`), so direct URLs and navigation agree.

| Route | Descriptor | Required grant (any of, unless noted) | Backend requests made by the page |
| --- | --- | --- | --- |
| `/hrms` | `hrms-overview` | HRMS module and company only; each widget is gated by the backend | `GET dashboard/` |
| `/hrms/attendance` | `my-attendance` | `attendance.view_own`, `attendance.view` | `GET attendance/me/` |
| `/hrms/leave` | `my-leave` | `leave.view_own`, `leave.view` | `GET leave/types/`, `leave/balances/me/`, `leave/requests/?self=true`; with request grant also `employees/me/`, `leave/reporting-managers/` |
| `/hrms/leave/request` | `request-leave` | `leave.request`; navigation hidden while My Leave is visible | `GET leave/request-options/`, `leave/reporting-managers/`, `POST leave/requests/` |
| `/hrms/holidays` | `holidays` | `holiday.view` (unchanged) | `GET holidays/` |
| `/hrms/employees` | `employees` | `employee.view_team`, `employee.view_all`, `employee.view` | `GET employees/`; `departments/` if `department.view`; `designations/` if `designation.view`; `eligible-memberships/` only if `employee.manage` |
| `/hrms/employees/:id` | `employees` | same as above | `GET employees/{id}/`; on edit only: `employees/`, `departments/`, `designations/` as permitted |
| `/hrms/attendance/manage` | `attendance-management` | `attendance.view_team`, `attendance.view_all`, `attendance.view` | `GET attendance/`, `attendance/summary/`; correction only with `attendance.manage` |
| `/hrms/leave/manage` | `leave-management` | `leave.view_team`, `leave.view_all`, `leave.view` | `GET leave/requests/`, `leave/types/`; holidays only with `holiday.view`; type writes only with `leave.manage` |
| `/hrms/leave/approvals` | `leave-approvals` | `leave.decide` | `GET leave/approvals/?status=pending`, `leave/requests/summary/`; decisions via approve and reject |

## 3. Personal and management navigation rules

- **Personal** (My Attendance, My Leave): own or legacy view only. Team or all read never opens them. Backend `/me/` endpoints and `self=true` remain the data sources.
- **Request Leave**: shown for `leave.request` unless the user already has personal leave view, in which case My Leave provides the same workflow. The route stays reachable by URL in either case.
- **Management** (Employees, Attendance Management, Leave & Holidays): team, all or legacy read. Manage and decide grants never open these pages by themselves; they only reveal the controls within a page the user can already read.
- **Approvals**: `leave.decide` only. No general leave read is needed.
- **Overview**: widgets are returned by the backend. Attendance check-in and check-out stay available to action-only users without history.
- Empty HRMS groups are hidden by the existing sidebar logic; duplicate ids are asserted absent in the scenario tests.

## 4. API integration details

- Every HRMS request goes through the shared axios client, which already carries the active company context.
- Lists and details return only backend-scoped records. The frontend never filters out records it should not have received.
- Mutations are treated as acknowledgments. After employee edits the detail is refetched. After decisions, cancellations, check-ins and corrections the list is reloaded.
- A 403 is shown as a missing-capability message; a 404 on personal or detail routes is shown as "not available to you" or "no employee record linked".
- Revocation: `PermissionContext` drops permissions for a previous company and re-evaluates route guards when permissions refresh. HRMS pages remount when permissions change, so cached page data cannot outlive a grant.

## 5. Request-only and decision-only workflows

**Request-only (`hrms.leave.request`, no leave read):**
1. Sidebar shows Request Leave and the Overview shows a Leave card linking to it.
2. The page loads `leave/request-options/` (active leave types, eligibility flags, the caller's own balances) and `leave/reporting-managers/`. Nothing else.
3. The form validates required fields, date order, reason, reporting manager and, when past requests are disallowed, the start date. The server still validates everything and its messages are shown.
4. On success the form clears, the success message stays visible and the options are refetched.
5. A missing employee record shows "No employee record is linked to your membership", and a 403 shows a permission message.

**Decision-only (`hrms.leave.decide`, no leave read):**
1. Sidebar shows Leave Approvals only.
2. The page loads `leave/requests/summary/` and `leave/approvals/?status=pending`. The approval projection supplies the employee, leave type, dates, duration, reason and the available balance. No balance or history endpoint is called.
3. Approve and reject refetch the list. Rejection requires a reason. A stale request shows the "no longer waiting" note.
4. Self-approval remains prohibited by the backend. The page offers no self-decision path because the backend excludes self from the decision population.

## 6. Employee profile compatibility fix

The Phase 3B report identified `EmployeeProfilePage` replacing its state with the PATCH response. The page now:

- saves with the PATCH request;
- on success, refetches `employees/{id}/` and replaces state with that authorized detail;
- on a 403 or 404 during the refetch, clears the record and shows "This employee is no longer available to you";
- on any other refetch failure, tells the user the save succeeded and to reload.

Trimmed responses therefore cannot corrupt the profile.

## 7. Legacy compatibility behavior

- Users holding only `hrms.employee.view`, `hrms.attendance.view` or `hrms.leave.view` keep every page they had before, because each legacy grant is included in its descriptor's `any` list.
- Users holding both a legacy and a new grant see the union.
- A legacy owner holds every active permission, so every HRMS entry except Request Leave (hidden because personal view is present) is visible. This was asserted in the scenario tests.
- No descriptor requires a legacy permission that was previously absent, and no legacy grant was removed.

## 8. Security verification

Frontend authorization is UX only; backend authorization remains authoritative. What was verified in this phase:

- **Navigation and route guards**: every acceptance profile in section 9 evaluated through the same functions used by the sidebar and route guard (`tests/hrms-access-scenarios.test.cjs`).
- **Request surface**: the request-only page calls only `leave/request-options/` and `leave/reporting-managers/` and never `employees/me/`, `leave/balances/me/`, `leave/requests/` or `leave/types/`. Verified by reading the page code, not by a browser network trace.
- **Decision surface**: the approvals page calls `leave/approvals/`, `leave/requests/summary/` and the decision endpoints only.
- **Manage surface**: eligible memberships, employee writes and department or designation writes are requested or rendered only under their manage grants.
- **Stale data**: company switching remounts HRMS pages; permission changes remount them; the permission context already rejects permissions from a previous company.
- **Module disablement**: module availability is required by every HRMS descriptor and by the HRMS layout.

## 9. Automated test results

Frontend (Node 24 running the `.cjs` tests directly; no test runner is configured in `package.json`):

- `node tests/navigation-access.test.cjs`: passed (existing 14 assertions).
- `node tests/hrms-access-scenarios.test.cjs`: passed. Profiles covered: own-only employee, own-only attendance, own-only leave, team-only reader, company-wide reader without manage, own plus team union, request-only, request plus own leave, request plus company-wide view, decision-only, action-only attendance (check-in only and both actions), authorized management, legacy-only, mixed legacy and new, legacy owner. Also: direct URL reachability for request, employees, approvals and personal leave; revocation to no grants; module disablement; no duplicate navigation entries.
- `npx tsc -b`: passed, exit 0.
- `npm run build` (`tsc -b && vite build`): passed.
- `npx oxlint`: 0 errors, 44 warnings. The HRMS warnings are the same `set-state-in-effect` pattern that exists across the codebase (for example in billing, roles, notifications and project-management pages). No new rule families were introduced. One new warning (exporting a helper from a component file) was removed by moving the helper to `features/hrms/errors.ts`.
- `git diff --check`: clean.

Backend (no backend code changed in this phase; run for integrated acceptance):

- Unified suite: 648 run, 646 passed, 0 failed, 0 errors, 2 skipped (the two ClamAV integration tests, which need `PULSE_PM_CLAMAV_INTEGRATION=1` and a reachable clamd; not run). Full output: scratch log `unified-run3.log`.

## 10. Browser acceptance

**Status: manual browser acceptance PASSED for the version tested before the refinements, as confirmed by the user (overall; per-row evidence not supplied). The author did not perform or observe the browser pass. Manual acceptance of the scenarios affected by the refinements was also confirmed by the user (overall; section 16.5).** No browser automation is installed in this environment (no Playwright, Chrome or Edge was found, and no jsdom or Testing Library is installed). An isolated QA environment with synthetic accounts now exists (section 14.3), and the full runbook with start commands, accounts, expected sidebars and per-row result fields is in [hrms-phase3c-qa-runbook.md](hrms-phase3c-qa-runbook.md). Every row of that runbook's result table is currently `NOT RUN`. The checklist below is the summary of the same scenarios.

Manual checklist (run against the QA database for each profile in section 9):

1. Own-only employee: sidebar shows My Attendance and My Leave only. Direct URL `/hrms/employees` shows Access denied.
2. Own-only attendance: My Attendance loads; check-in or check-out visible only with action grants; `/hrms/attendance/manage` denied.
3. Own-only leave: My Leave shows own balances and requests; no request form without `leave.request`.
4. Team-only reader: Employees, Attendance Management and Leave & Holidays visible; directory shows direct reports only; no Edit button; My Attendance and My Leave hidden; `/hrms/attendance` denied.
5. Company-wide reader without manage: directory and management pages visible; no Add, Edit, Correct or Approve/Reject controls; no eligible-membership request in the network panel.
6. Request-only: sidebar shows Request Leave only; `/hrms/leave/request` submits a valid request; the network panel shows no `employees/me`, `balances/me`, `leave/requests` or `leave/types` requests; past-date and missing-manager errors appear client-side or from the server.
7. Decision-only: sidebar shows Leave Approvals only; the approvals list loads without any `leave/requests/` or balances request; approve and reject refetch the list; rejection requires a reason; a request already decided shows the stale note.
8. Authorized management: Add employee, Edit and department or designation controls visible; attendance correction and leave-type writes visible; the profile edit refetches the employee after save.
9. Legacy-only: every page the user had before remains visible.
10. Missing employee mapping: My Attendance and My Leave show the "no employee record linked" message; Overview shows the mapping notice.
11. Permission revocation during a session: with the page open, revoke the grant and reload permissions; the page disappears on refresh and direct URL access is denied.
12. Company switching: open an HRMS page for company A, switch to company B; the page remounts and shows only company B data.
13. Module disablement: disable HRMS; all HRMS navigation and routes close.
14. Project Management: navigation and routes unchanged.
15. Responsive layout: check the sidebar, tables and the leave form at narrow widths; keyboard focus and labels on the request form.

## 11. Files changed

Frontend, new:

- `frontend/src/features/hrms/pages/RequestLeavePage.tsx`
- `frontend/src/features/hrms/components/LeaveRequestForm.tsx`
- `frontend/src/features/hrms/errors.ts`
- `frontend/tests/hrms-access-scenarios.test.cjs`

Frontend, modified:

- `frontend/src/app/navigation/access.ts`
- `frontend/src/app/App.tsx`
- `frontend/src/features/hrms/api.ts`
- `frontend/src/features/hrms/types.ts`
- `frontend/src/features/hrms/layouts/HrmsLayout.tsx`
- `frontend/src/features/hrms/pages/AttendancePage.tsx`
- `frontend/src/features/hrms/pages/EmployeeProfilePage.tsx`
- `frontend/src/features/hrms/pages/EmployeesPage.tsx`
- `frontend/src/features/hrms/pages/HrLeaveApprovalsPage.tsx`
- `frontend/src/features/hrms/pages/HrmsDashboardPage.tsx`
- `frontend/src/features/hrms/pages/LeavePage.tsx`

Documentation:

- `docs/audits/hrms-granular-authorization-phase3c.md` (this report)

Pre-existing changes preserved and not part of this phase: `DashboardLayout.tsx`, `SidebarGroup.tsx`, `ProjectDetailsPage.tsx`, `permission-navigation-audit.md`, `docs/design-system/`.

## 12. Known limitations and blockers

- **Browser acceptance is unverified** (section 10). The checklist must be run before any claim that the browser scenarios pass.
- **Department and designation lookups** require `department.view` and `designation.view`. A manage-only user without those grants gets empty department and designation choices in the employee form. This follows the backend contract and was not widened.
- **Reporting manager choice** in the employee editor requires reading the employee list. A user who can manage employees without any read grant cannot pick a manager. Such a user cannot open the directory either.
- **Approval projection** does not include department or reporting-manager columns, so the approvals table no longer shows them. The backend projection is minimal by design.
- **Available balance on approvals** is the backend's per-request value (one balance computation per request).
- **Overview** still makes one dashboard request for all widgets; widget-level gating is applied to what is rendered, not to the request.
- **Leave & Holidays** still shows leave types and holidays to users who can read them, including inactive leave type details, matching existing legacy behavior.
- **My Profile** keeps its existing placement (`hidden` in the descriptors). This phase did not change how it appears in navigation.
- **Lint warnings** (44) follow the existing codebase pattern and are not errors.
- **Action-only attendance has no sidebar entry.** My Attendance requires a view grant (`view_own` or legacy `view`), as it did before this phase. A user with only `check_in` or `check_out` has no sidebar entry. The check-in buttons are rendered on the Overview page at `/hrms` when the backend reports `can_check_in`, so the action remains reachable by direct URL. Whether a user can reach it through the UI without typing the URL is unverified. Changing the entry would widen the navigation rule and was not done without approval.
- **Management workflow limits (section 14.1).** A manage-only user without department or designation view cannot assign those lookups; a manage-only user without employee read cannot choose a reporting manager. A minimal management-options API is proposed but **not built**; it requires approval.
- No contract blocker was found that requires an authorization decision. Nothing in this phase changed backend authorization behavior.

## 13. Readiness for integrated Phase 3 acceptance

Ready for review as a local checkpoint:

- Frontend build, typecheck and lint pass with no errors.
- Scenario and descriptor tests pass for every required profile.
- The unified backend suite runs against the accepted backend commit with no backend change.

Before integrated acceptance:

1. Run the browser checklist in section 10 using the QA runbook (environment ready; section 14.3). Record the evidence per row. Browser acceptance is not passed until a tester has filled the result table.
2. Review the three known UX limitations in section 12 (department and designation lookups for manage-only users, the reporting-manager dependency, and the approval table columns).
3. Confirm the legacy compatibility expectations with the business before any grant migration. This phase does not migrate grants.

## 14. Phase 3C Final Acceptance addendum

Scope of this pass: management workflow limits, legacy navigation verification, an isolated QA environment, read-only API evidence, and a security review. No application code was changed in this pass, so the 648-test backend suite was not rerun. The frontend checks in section 9 still apply because one earlier `EmployeeForm.tsx` edit was made after them. Nothing was committed, pushed or synchronized, and no persistent database record was touched.

### 14.1 Management workflow limits

Finding: the department, designation and reporting-manager fields are optional in the employee form, and the backend contract was not widened.

- **Creating an employee without department, designation or manager works** for a manage-only user. Those fields are sent empty.
- **Editing an employee keeps saved lookups.** When the lookup lists are empty (no `department.view`, `designation.view` or employee read), the selects are disabled and show the saved name (`lookupUnavailable`). A blank select cannot clear the saved value.
- **Assigning a department or designation** needs the matching `.view` grant. Without it, the manage-only user cannot assign one. This limits a workflow but does not block the core flow.
- **Choosing a reporting manager** needs employee read, because the choices come from the directory list. A manage-only user without any employee read cannot assign a manager. This is a real limit for HR-style setup and is not resolved without a backend change.
- **Approval table** no longer shows department or reporting-manager columns. The decision needs employee name, leave type, dates, days and available balance, and all of these are present. This is acceptable under the brief.

Proposed (not built, needs approval): a minimal read-only management-options endpoint, for example `GET /plugins/hrms/management-options/`.

- Gated by `hrms.employee.manage` only.
- Returns company-scoped ids and display names for departments, designations and active members eligible as reporting managers. No employee detail, reporting lines, status or other fields.
- Grants no broader read permission. Other endpoints, action target scopes and leave decision semantics do not change.
- Cost: one new endpoint and its tests. It changes an authorization contract, so it is not implemented here.

Decision needed from the owner: approve the management-options endpoint, or accept that manage-only users cannot assign departments, designations or managers in 3C.

### 14.2 Legacy navigation verification

- Legacy `hrms.employee.view`, `hrms.attendance.view` and `hrms.leave.view` remain in the `any` lists of the employee, attendance-management and leave-management descriptors, and of My Attendance and My Leave. Nothing that was visible before is hidden now.
- Legacy-only and mixed users see management entries, because a legacy `view` grant already includes the self and direct-report scope. This matches the baseline. The grant's scope is still implemented by `authorized_employees`.
- Verified with the QA accounts (API probe, section 14.4): `qa-legacy-only` (Lena Legacy) sees only herself in the directory, and `qa-mixed` (Mo Mixed) sees only herself. Both have no direct reports, so the management entries are self-only in data. The entries remain visible as the legacy compatibility expectation.
- Narrowing these entries for ordinary self-service users would require knowing whether a user has direct reports. That cannot be derived from role names and needs a backend capability. It is **not** changed in this pass and needs approval.

### 14.3 QA environment

- Database: `pulse_qa_hrms_phase3c`, created and migrated through the QA settings module only. The database name is asserted in the settings module. The persistent database was not inspected or modified.
- Seeded (idempotent script, QA settings only): 2 companies (QA Acme, QA Beta), 19 `@qa.invalid` users, 20 memberships, 19 employees, 3 pending leave requests, 4 attendance records, 1 holiday, 1 leave type.
- Permissions in the QA database: 25 active HRMS permissions; the nine scoped read permissions are present.
- Servers (started for this pass; stop them as described in the runbook cleanup): backend `localhost:8100`, frontend `localhost:5180`. The backend answers the login route with 403 without a CSRF token, which means it is up. The frontend returns 200.
- Runbook: [hrms-phase3c-qa-runbook.md](hrms-phase3c-qa-runbook.md), with start commands, credentials, 15 account scenarios, the sidebar, accessible and denied pages, expected data and actions, step-by-step verification, the result table and cleanup.

### 14.4 Read-only API evidence

These are HTTP status codes from GET requests, obtained by logging in through the QA backend with each synthetic account and refreshing into company 1 (Acme) or company 2 (Beta). They are **API evidence, not browser evidence**. The probe script is in the repository (`scripts/qa/hrms-phase3c/probe_api.py`).

| Account | employees | attendance | leave/requests | leave/approvals | request-options | reporting-managers | eligible-memberships | holidays |
|---|---|---|---|---|---|---|---|---|
| qa-own-leave (Acme) | 403 | 403 | 200 | 403 | 403 | 403 | 403 | 403 |
| qa-own-attendance | 403 | 200 | 403 | 403 | 403 | 403 | 403 | 403 |
| qa-own-employee | 200 | 200 | 200 | 403 | 403 | 403 | 403 | 403 |
| qa-team-lead | 200 | 200 | 200 | 403 | 403 | 403 | 403 | 403 |
| qa-company-reader | 200 | 200 | 200 | 403 | 403 | 403 | 403 | 403 |
| qa-own-plus-team | 200 | 403 | 200 | 403 | 403 | 403 | 403 | 403 |
| qa-request-only | 403 | 403 | 403 | 403 | 200 | 200 | 403 | 403 |
| qa-decision-only | 403 | 403 | 403 | 200 | 403 | 403 | 403 | 403 |
| qa-action-attendance | 403 | 403 | 403 | 403 | 403 | 403 | 403 | 403 |
| qa-hr-manager | 200 | 200 | 200 | 200 | 403 | 403 | 200 | 200 |
| qa-legacy-only | 200 | 200 | 200 | 403 | 403 | 403 | 403 | 403 |
| qa-mixed | 200 | 200 | 200 | 403 | 403 | 403 | 403 | 403 |
| qa-legacy-owner | 200 | 200 | 200 | 200 | 200 | 200 | 200 | 200 |
| qa-missing-mapping | 403 | 403 | 200 | 403 | 403 | 403 | 403 | 403 |
| qa-inactive-mapping | 403 | 200 | 403 | 403 | 403 | 403 | 403 | 403 |
| qa-multi-role | 403 | 200 | 403 | 403 | 403 | 403 | 403 | 403 |
| qa-switch-user (Acme) | 403 | 403 | 200 | 403 | 403 | 403 | 403 | 403 |
| qa-switch-user (Beta) | 200 | 403 | 200 | 403 | 403 | 403 | 403 | 403 |

Read as checks:

- Record counts (`probe_counts`): `qa-missing-mapping` leave requests 0; `qa-inactive-mapping` attendance 0; `qa-own-attendance` attendance 1; `qa-team-lead` directory 3 (Olu, Ina, Mia); `qa-company-reader` directory 17; `qa-hr-manager` directory 17; `qa-switch-user` Beta directory 2; `qa-own-leave` leave requests 0 (Leo has none in the seed).
- Approvals (`probe_approvals`, pending): `qa-decision-only` sees only Rita Requester; `qa-hr-manager` and `qa-legacy-owner` see Ava, Olu and Rita.
- The `qa-own-plus-team` attendance 403 is expected: that account has no attendance grant.
- `qa-request-only` reaches `reporting-managers` (200) but not `eligible-memberships` (403), which matches the request-only page's dependencies.

Known gap from this evidence: `qa-action-attendance` gets 403 on every list endpoint. Its check-in and check-out actions are not probed here (they write data). See section 12.

### 14.5 Security verification

Remount plus query-cache isolation (code reading):

- `HrmsLayout` renders `<Outlet key={pageKey}>` where `pageKey` is the company id plus the sorted permission list. A company switch or any permission change therefore remounts every HRMS page.
- The frontend has no query-cache library. `package.json` contains no react-query, SWR or similar, and the scan found no module-level caches or maps in `features/hrms`. HRMS data lives only in component state, so remounting discards it.
- `PermissionContext` uses a generation counter and drops responses from earlier requests and from a previous company. It also listens to `pulse:permissions-changed`.
- Conclusion: remount is sufficient for HRMS pages. A response that was in flight before the remount completes on an unmounted component, and React discards its state update. The backend token also carries the company, so the API cannot return another company's data for the new context. Caveat: Project Management pages are not keyed this way; they are outside this phase.

Stale responses restoring sensitive data:

- No stored response survives a remount. The only client-side state that persists is the company id and the cached permission list, which the permission context replaces after a change.
- Backend authorization is authoritative. The API probe (section 14.4) shows the backend denies forbidden endpoints for each profile, so a stale or hand-typed URL cannot display data the account is not allowed to read.

Direct URLs: every HRMS route is wrapped by `ProtectedPermissionRoute`, which uses the same `hasAccess` as the sidebar. The scenario test covers reachability for the request, employees, approvals and personal leave routes. The probe confirms the backend denial for the forbidden endpoints behind those pages.

Legacy compatibility: covered by the scenario test (legacy-only, mixed, legacy owner) and by the probe, which shows legacy users keep employee, attendance and leave access that they had before.

Action-only workflows: the check-in and check-out buttons on the Overview page depend on `can_check_in` from the backend, and on `hrms.attendance.check_in` in the frontend. No frontend path lists the action-only user's data. The navigation gap is in section 12.

Trimmed mutation responses: the caller audit from the previous pass stands. Callers of employee create, attendance correction, leave decisions, leave create and cancel, and check-in and check-out ignore the body or reload. The only caller that read the body, `EmployeeProfilePage` save, now refetches the employee after PATCH, so the trimmed response does not blank the profile. A 403 or 404 refetch shows "This employee is no longer available to you."

### 14.6 Status

- **Browser acceptance: user-confirmed PASS (overall).** Superseded by section 15 for the commit gate.
- Automated checks: section 9 results stand. The backend suite was not rerun because no application code changed in this pass.
- Not committed, not pushed, no persistent database changes, no permission synchronization, no existing role grant changed, no Phase 4 work.
- Pending approvals: (1) the management-options endpoint in section 14.1, and (2) any change to legacy management navigation in section 14.2. Also decide whether the action-only navigation gap (section 12) needs a fix before acceptance.

## 15. Final checkpoint: approved refinements and commit gate

### 15.1 Manual browser acceptance

- **User-confirmed: PASSED (overall).** The user reported that manual browser acceptance passed against the QA environment in section 14.3.
- The author did not perform or observe the browser pass. No per-row evidence (screenshots, network logs or the runbook result table) was supplied, so the per-row results in the runbook are recorded as overall confirmation only.
- This is separate from automated verification (section 15.3).

### 15.2 Approved refinements: status at the checkpoint

This table records the state at the checkpoint. Section 16 supersedes it: every item below is now implemented.

| Refinement | Status | Evidence |
|---|---|---|
| Minimal employee management-options endpoint | **Not implemented.** No route, controller or frontend call exists. | No match for `management-options` in `plugins/hrms`, `backend/apps` or `frontend/src`. |
| Department, designation and reporting-manager selection | **Partial.** Works through the existing lists for users with the matching view or employee read grants. Manage-only users without those grants cannot assign these values (section 14.1). | `EmployeeForm` lookups gated by grants; `lookupUnavailable` keeps saved values read-only. |
| Action-only My Attendance navigation | **Not implemented.** My Attendance still requires `hrms.attendance.view_own` or legacy `hrms.attendance.view`. | `frontend/src/app/navigation/access.ts`, `my-attendance` descriptor. |
| Independent check-in and check-out controls | **Implemented on the Overview page (`/hrms`), partial on My Attendance.** The Overview renders Check in and Check out from separate `can_check_in` and `can_check_out` conditions with their own permissions. My Attendance keeps a single toggle that shows Check out only when an open record exists. | `HrmsDashboardPage.tsx` lines 78 and 79; `AttendancePage.tsx` line 21. |
| No unauthorized attendance history requests | **Implemented, by code reading.** The Overview calls only the dashboard endpoint and never an attendance-history endpoint. My Attendance calls `attendance/me/` only when the page is reachable, which requires a view grant. HR attendance calls live only in `HrAttendancePage`, behind attendance-management navigation. | `grep` of `getMyAttendance`, `getAttendance` and `getAttendanceSummary` across `features/hrms`. |
| Reproducible and isolated QA tooling | **Not in the repository.** The QA settings module, seed script and probe scripts are in the scratch folder outside the repo. The runbook refers to them, so it cannot be reproduced from a clean checkout. | `git ls-files` finds no QA files; the scratch folder is outside the repo. |

### 15.3 Automated verification (current code)

- Backend: the unified suite recorded in section 9 is 648 run, 646 passed, 0 failed, 0 errors, 2 skipped (ClamAV). No backend file has changed in the working tree since commit `5fa3ae9`, so that run corresponds to the current backend. It was not repeated.
- Frontend, rerun for this checkpoint because the frontend changed after the earlier run:
  - `node tests/navigation-access.test.cjs`: passed (14 assertions).
  - `node tests/hrms-access-scenarios.test.cjs`: passed.
  - `npx tsc -b`: exit 0.
- Automated checks do not cover the approved refinements that are not implemented (15.2).

### 15.4 Commit gate

**Not committed.** The checkpoint rule is to report incomplete approved refinements before committing. Four items are open:

1. Management-options endpoint not implemented. This changes an authorization contract and needs backend tests, so the affected backend suites must be rerun.
2. Action-only My Attendance navigation not implemented. This changes the navigation rule.
3. My Attendance check-in and check-out not independent (single toggle). Partial.
4. QA tooling not in the repository, so it cannot be reproduced.

Committing now would record the current state with these gaps. Decision needed from the user: implement items 1 to 4 and then commit, or commit the current state with the gaps stated in the commit body.

### 15.5 Working tree at this checkpoint

- Phase 3C files are modified or untracked, as listed in section 11.
- **Pre-existing, unrelated, not staged:** `frontend/src/app/layouts/DashboardLayout.tsx`, `frontend/src/app/layouts/SidebarGroup.tsx`, `frontend/src/features/project-management/pages/ProjectDetailsPage.tsx`.
- **Preserved, untracked, not staged:** `docs/audits/permission-navigation-audit.md`, `docs/design-system/`, the backup branch `backup/phase2-concurrent-595b2dd`.
- Line endings: several tracked files show `LF will be replaced by CRLF` warnings from Git. This is a Windows line-ending setting, not a content change.

### 15.6 QA environment cleanup

**Held, not run.** The QA servers (`localhost:8100`, `localhost:5180`) and the database `pulse_qa_hrms_phase3c` are kept because a commit decision and any re-verification of items 1 to 4 need them. Cleanup in the runbook (section 8) can run on request. The database name will be checked before any drop.

### 15.7 Readiness

- Persistent database impact assessment: not started. It depends on the decisions in 15.4 and on a final list of grant changes, if any.
- Phase 4: not started.
- Persistent database: not accessed. No permission synchronization, role-grant change, legacy deactivation or push was performed.

## 16. Refinement implementation and verification (this pass)

Scope: the four approved implementation items, the QA tooling move, and the refreshed QA environment. No commit, push, QA cleanup, persistent database access, permission synchronization or Phase 4 work was performed. No new permission codenames were introduced.

### 16.1 Backend

- **Management-options endpoint.** `GET /plugins/hrms/management-options/` (`controllers/management_options.py`, route in `urls.py`). Gated by `hrms.employee.manage` alone. Returns three lists, `departments`, `designations` and `reporting_managers`, each item `{id, name}` only. Departments and designations are active and company-scoped. Reporting managers are active employees in the company. No employee detail, status, reporting line or other field is returned.
- **Employee writes** are unchanged. The existing serializer rejects department, designation and manager IDs from another company (tested).
- **Action-only attendance** is unchanged on the server: check-in and check-out require their own grants, and `attendance/me/` and `attendance/` return 403 for a user with only those grants (tested).

### 16.2 Frontend

- **Navigation (`access.ts`).** My Attendance accepts `hrms.attendance.check_in` and `hrms.attendance.check_out` in addition to the personal view grants. Employees & Organization accepts `hrms.employee.manage`. The route guards use the same descriptors, so the sidebar and direct URLs agree.
- **My Attendance (`attendanceAccess.ts`, `AttendancePage.tsx`).** The page requests `attendance/me/` only when the user holds `view_own` or the legacy `view`. Check in and Check out are separate buttons, each shown only with its own permission. With history, an open record decides which button is enabled. Without history, both stay enabled and the server decides. History card and table are rendered only with history. The success message uses the time in the server's response.
- **Employee directory (`EmployeesPage.tsx`).** The directory is requested only with team, all or legacy employee read. Without it, a notice replaces the table and Add employee still works. Management options are requested only with `hrms.employee.manage`.
- **Employee form (`EmployeeForm.tsx`).** Department, designation and manager choices come from the management options. A saved value that is inactive or not listed stays selectable (`withCurrent`), so saving cannot clear it. This replaces the earlier read-only fallback.
- **Profile editor (`EmployeeProfilePage.tsx`).** Choices load from the management options when the editor opens.
- **Overview (`HrmsDashboardPage.tsx`).** Unchanged in this pass. It already had independent check-in and check-out buttons driven by `can_check_in` and `can_check_out`, and it makes no attendance-history request.

Test changes, all intentional:

- `tests/navigation-access.test.cjs`: the assertion that a check-in grant alone does not open My Attendance is now the approved behavior, so the assertion expects access.
- `tests/hrms-access-scenarios.test.cjs`: two action-only expectations that required an empty sidebar were removed. Action-only expectations now show My Attendance. Manage-only, check-in-only and team-read cases were added, plus direct-URL checks.
- `tests/hrms-attendance-controls.test.cjs` (new): tests the pure attendance rules, including action-only (no history request, independent actions), check-in only, history readers with open and closed records, loading and busy states, the legacy view, and team or company attendance read without own history.

### 16.3 QA tooling (moved into the repository)

`scripts/qa/hrms-phase3c/`: `qa_guard.py`, `qa_settings.py`, `create_qa_db.py`, `seed_qa.py`, `probe_api.py`, `drop_qa_db.py`. Details and commands are in the runbook.

- The database name must match `pulse_qa_<suffix>` and must differ from the persistent name in the root `.env`. The persistent name is read only for comparison and is never printed. Settings, seed, create and drop all apply this check.
- The seed requires `PULSE_QA_CONFIRM_DATABASE` to equal the active database name, and requires `DJANGO_SETTINGS_MODULE=qa_settings`.
- The password comes from `PULSE_QA_PASSWORD` (12 or more characters). No credential or personal path is in any committed file. A scan of the new and changed files found none.
- The private storage path is in the system temp directory, not a personal path.
- The probe sends GET requests only.
- The drop script requires `--confirm` with the exact name.

Reproducibility check: a throwaway database, `pulse_qa_repro_check`, was built from nothing with the repo scripts: create, migrate, `seed_core_permissions` and `sync_plugin_permissions` (97 permission records), seed (`companies 2, qa_users 20, employees 19`), then dropped with the guarded script. The throwaway database was used only for this check.

### 16.4 Verification results

Automated, on the current code:

| Check | Command | Result |
|---|---|---|
| New refinement tests | `manage.py test apps.company_modules.tests.test_hrms_phase3c_refinements` (QA settings) | 7 run, OK |
| Unified backend regression | the unified command from section 9, QA settings (test database `test_pulse_qa_hrms_phase3c`) | Ran 655 tests, OK (skipped=2, ClamAV) |
| Django system check | `manage.py check` | 0 issues |
| Migrations | `manage.py makemigrations --check --dry-run` | No changes detected |
| Frontend scenario and navigation tests | `node tests/navigation-access.test.cjs`, `hrms-access-scenarios.test.cjs`, `hrms-attendance-controls.test.cjs` | all passed |
| TypeScript | `npx tsc -b` | exit 0 |
| Production build | `npm run build` | exit 0 |
| Lint | `npx oxlint src` | 0 errors, 44 warnings (same count as the previous baseline) |

Notes on the counts:

- The unified run went from 648 to 655 tests. The 7 added tests are the refinement file. Skips are the same two ClamAV integration tests.
- The unified run used the QA settings module, so Django's test runner created and destroyed `test_pulse_qa_hrms_phase3c`. Earlier accepted runs used the default settings, which derive the test database name from the persistent database name. This run did not touch that name.
- Two test failures were fixed during this pass. Both were in the new test file, not in application code. One fixture left the outsider's company without HRMS installed, which the module gate correctly denied. One assertion expected the old navigation behavior, which is the approved change.

Automated tests cover the cross-company cases: `test_options_are_scoped_to_the_requested_company` (a manage user in another company sees only that company's options), `test_cross_company_lookup_ids_are_rejected_on_write` (department and manager IDs from another company return 400 and create nothing), and `test_options_contain_only_active_company_scoped_id_and_name`.

Action-only tests cover the no-read-request condition: `test_action_only_user_checks_in_and_out_without_history_reads` asserts that `attendance/me/` and `attendance/` return 403 for a user holding only the action grants, and that check-in and check-out return only `{id, status, check_in_at}` or `{id, status, check_out_at}`. `test_check_in_only_user_cannot_check_out` covers independence.

Live QA probe (`probe_api.py`, read-only, against the refreshed QA backend; status and record count):

| Account | employees | attendance/me | management-options |
|---|---|---|---|
| qa-manage-only (Acme) | 403 | 403 | 200 |
| qa-hr-manager (Acme) | 200 / 17 | 403 | 200 |
| qa-legacy-owner (Acme) | 200 / 17 | 200 / 0 | 200 |
| qa-team-lead (Acme) | 200 / 3 | 403 | 403 |
| qa-company-reader (Acme) | 200 / 17 | 403 | 403 |
| qa-action-attendance (Acme) | 403 | 403 | 403 |
| qa-inactive-mapping (Acme) | 403 | 404 | 403 |
| qa-switch-user (Beta) | 200 / 2 | 403 | 403 |

Action-only attendance returns 403 on every read endpoint in the probe. The inactive-mapping account gets 404 on `attendance/me/`, so its page shows the "no employee record linked" message.

Browser: none performed by the author.

### 16.5 Manual acceptance status

- **Previously tested version:** user-confirmed PASS (overall), as recorded in section 0 and the runbook.
- **Affected scenarios, user-confirmed PASS (overall, no per-row evidence supplied):** 2, 4, 5, 8, 9 (attendance page only), 11, 12, 14, 15, and the new checks 6.1 to 6.6 in the runbook (manage-only creation, action-only My Attendance, Overview controls, My Attendance history, editing keeps saved lookups, and team and company readers).
- **Unaffected, previous PASS still applies:** 1, 3, 6, 7, 10, 13, and the revocation, module-disablement and Project Management checks.

### 16.6 QA environment

- `pulse_qa_hrms_phase3c` was refreshed with the repo seed, which is idempotent. Counts: 2 companies, 20 `@qa.invalid` users, 19 employees. The new account `qa-manage-only` is included.
- The backend is running on `localhost:8100` under `qa_settings` with the QA database name. The frontend is running on `localhost:5180`, and `AttendancePage.tsx` is served with the changes (HTTP 200).
- Cleanup was performed after the user's acceptance (section 17).

### 16.7 Remaining limitations

- **Manage-only users can create employees but cannot edit existing ones.** Editing needs the employee record to prefill the form, and loading that record needs employee read. The server's PATCH endpoint accepts writes for a manage user, but the UI has no record to edit without read access.
- **Manage-only users see no directory.** Duplicate employee numbers are rejected by the server, not checked in the browser, because the browser has no directory to compare against.
- **Action-only users see no status for today.** They see the button result and the time returned by the server, not their own history. This is by design.
- **Overview is unchanged** and is not a sidebar entry for most accounts. Direct URL access to `/hrms` remains allowed to any user with the HRMS module.
- **Lint warnings** follow the existing codebase patterns. `AttendancePage` now has an `exhaustive-deps` warning for `loadHistory`, the same pattern as the previous page's load effect. The total is still 44 warnings and 0 errors.
- **Manual acceptance** of the affected rows is confirmed by the user (overall). Commit: see section 17.

### 16.8 Working tree and commit status

- Commit: see section 17. Not pushed.
- Phase 3C changes are modified or untracked as listed in section 11, plus the new files: `management_options.py`, `attendanceAccess.ts`, `test_hrms_phase3c_refinements.py`, `hrms-attendance-controls.test.cjs`, the QA scripts under `scripts/qa/hrms-phase3c/`, and the runbook.
- **Not staged and not part of this change:** `frontend/src/app/layouts/DashboardLayout.tsx`, `frontend/src/app/layouts/SidebarGroup.tsx`, `frontend/src/features/project-management/pages/ProjectDetailsPage.tsx`, `docs/audits/permission-navigation-audit.md`, `docs/design-system/`, and the backup branch `backup/phase2-concurrent-595b2dd`.
- Phase 4: not started. Persistent database impact assessment: not started.

## 17. Acceptance, commit and QA cleanup

- **Manual acceptance:** the user confirmed that manual browser acceptance passed for the rows that were NOT RUN in section 16.5. The confirmation is overall; per-row evidence was not supplied. Recorded as user-confirmed, not as author-observed.
- **Commit scope:** the Phase 3C implementation, its tests, the QA tooling under `scripts/qa/hrms-phase3c/`, and this report and the runbook.
- **Excluded from the commit:** `frontend/src/app/layouts/DashboardLayout.tsx`, `frontend/src/app/layouts/SidebarGroup.tsx`, `frontend/src/features/project-management/pages/ProjectDetailsPage.tsx` (pre-existing unrelated changes), `docs/audits/permission-navigation-audit.md` and `docs/design-system/` (existing untracked files), and the backup branch `backup/phase2-concurrent-595b2dd`.
- **Before commit:** the staged files were scanned for credentials, the QA password, environment values and personal filesystem paths. None were found.
- **QA cleanup:** the QA servers were stopped by process ID and the QA database `pulse_qa_hrms_phase3c` was dropped with `drop_qa_db.py`, after the database name was verified. The persistent database was not accessed.
- **Not started:** Phase 4, the persistent database impact assessment, persistent permission synchronization, and any push.
