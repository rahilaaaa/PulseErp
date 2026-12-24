# Phase 2: permission-driven navigation

Implemented on 21 December 2026. Manual Phase 2 browser acceptance was subsequently confirmed and approved by the user. The pre-existing unrelated edits listed below remain outside the Phase 2 checkpoint.

## Original and implemented behavior

Previously, the main sidebar linked to Overview, core management pages, and module groups. The HRMS group always included HRMS Overview and nested My Attendance and My Leave. The Project Management group nested My Tasks. Attendance Management and Leave & Holidays were hidden unless a user held both view and manage, even though their routes and read APIs required view alone. There was no standalone Holidays page.

Now the main sidebar offers Overview, authorized core links, then independently authorized My Attendance, My Leave, Holidays, and My Tasks. My Profile remains in the account area. HRMS contains only management links, and its Overview is absent from ordinary navigation; `/hrms` and its component remain available for bookmarks. Project Overview remains in the Project Management group, independently gated from every sibling page. Empty module groups are omitted. Each personal feature requires its module to be installed, enabled, entitled (`can_access` and `status`), and its effective permission to be present.

Example: an attendance-view-only member sees `Overview → My Attendance → HRMS / Attendance Management`; the management page shows scoped read-only records and no correction button. A task-view-own-only member sees `Overview → My Tasks` without a Project Management group. A holiday-view-only member sees `Overview → Holidays`. A member with no business permissions sees Overview, Company Details, Billing, and My Profile, consistent with existing core access rules. Company Details and Billing remain visible because their backend authorization requires separate Phase 4 work.

## Shared access rules and route mapping

`frontend/src/app/navigation/access.ts` defines stable ID, label, path, module, permissions, ALL/ANY semantics, optional secondary ANY requirement, workspace requirement, placement, icon and exact-match behavior. `hasAccess` drives sidebar filtering. `ProtectedPermissionRoute` reads the same descriptor's permission rule for routes; existing `HrmsLayout` and `ProtectedProjectManagementRoute` enforce module availability on direct URLs. Detail routes inherit the relevant parent guard. Module availability is verified again by module APIs. The Project Management guard now reloads after module updates.

| Route | Effective frontend permission | Module |
| --- | --- | --- |
| `/dashboard` | Active authorized workspace | Core |
| `/modules`, `/roles`, `/users` | `modules.view`, `roles.view`, `users.view` respectively | Core |
| `/company-details`, `/billing`, `/profile` | Existing authenticated workspace access | Core |
| `/hrms` | Existing HRMS module access | HRMS |
| `/hrms/attendance`, `/hrms/attendance/manage` | `hrms.attendance.view` | HRMS |
| `/hrms/leave`, `/hrms/leave/manage` | `hrms.leave.view` | HRMS |
| `/hrms/holidays` | `hrms.holiday.view` | HRMS |
| `/hrms/employees` and `/:id` | `hrms.employee.view` | HRMS |
| `/hrms/leave/approvals` | `hrms.leave.decide` | HRMS |
| `/projects/overview` | `project_management.overview.view` | Project Management |
| `/projects/list` and `/:projectId` | `project_management.projects.view_own` OR `.view_all` | Project Management |
| `/projects/my-projects` | `project_management.projects.view_own` | Project Management |
| `/projects/my-tasks` | `project_management.tasks.view_own` | Project Management |
| `/projects/task-reviews` | `project_management.submissions.review` OR `.view_project` OR `.view_all` | Project Management |
| `/projects/calendar`, `/projects/reports`, `/projects/settings/submission-policies` | `project_management.calendar.view`, `project_management.reports.view`, `project_management.policies.view` respectively | Project Management |
| `/projects/task-board` | `project_management.board.view` AND one of `project_management.tasks.view_own`, `.view_project`, `.view_all` | Project Management |
| `/projects/tasks/:taskId` | One of the three task view permissions; detail route intentionally differs from Task Board | Project Management |

The dedicated Holidays page uses the existing company-scoped holiday GET API and displays loading, error, empty and populated states. It has no write controls. Existing holiday management stays on Leave & Holidays. That management page now skips its holiday fetch if the member lacks `hrms.holiday.view`; a leave-view-only member can still read leave requests and types. Attendance correction controls appear only with `hrms.attendance.manage`; the PATCH API retains its own guard. Personal attendance and leave action controls also respect their action permissions. All backend authorization and data scopes are unchanged.

## Scope and limitations

`hrms.employee.view` allows the existing scoped employee directory and details, including self and direct reports; it is not an own-profile-only permission. My Profile is the authenticated user profile, not an employee directory. Attendance check-in/check-out-only members retain their authorized API and Overview buttons. A leave-request-only member retains the request API, but the current UI has no standalone request form without `hrms.leave.view`; the Overview leave widget is view-gated. These members cannot open the history/balance pages because those pages fetch view-protected data. No broader view permission was granted to them. Company Details and Billing need a later backend authorization decision; this phase leaves their existing behavior intact. Module checks and frontend hiding improve navigation consistency but do not replace backend permissions.

### Carried forward to Phase 3

- A leave-request-only user cannot access the request form without `hrms.leave.view`, although the request API remains authorized.
- Personal and management page visibility needs more granular HRMS permissions to avoid using the same view grant for both surfaces.
- Existing own, direct-report, and company-wide record scope semantics need refinement. Phase 2 did not change those scopes.

## Verification and acceptance

**Codex automated verification:** The frontend production build passed. Frontend lint passed with existing warnings. Django system checks passed; `makemigrations --check --dry-run` found no changes and `migrate --plan` showed no operations. Fourteen focused shared-access assertions passed with Node. `git diff --check` passed. The unified core, HRMS and Project Management Django suite exited 0 using Django's temporary test database. Two skip markers were observed; the command capture truncated the final summary, so the exact test count is unavailable. The 621-test total in the Phase 1 report is not used as a Phase 2 result.

**User-confirmed manual browser acceptance:** The user reported successful completion of the Phase 2 manual browser acceptance scenarios and explicitly approved Phase 2 acceptance. Codex did not independently observe that browser session. This is recorded as user confirmation, separate from the automated results above.

### Manual QA setup and checklist

The following is the isolated QA setup and scenario checklist prepared by Codex before the user's manual acceptance report. Use a disposable database and a separate local backend settings module pointed at that database. Create synthetic companies, members, employee mappings, and roles there only. Keep the ordinary development database and all real employee role assignments untouched. One company should have HRMS and Project Management available; a second should have different module availability and grants. Prepare synthetic accounts with (a) no business permissions, (b) attendance view only, (c) attendance check-in only, (d) leave view only, (e) leave request only, (f) holiday view only, (g) task view own only, (h) mixed HRMS and Project permissions, and (i) existing administrator grants. Do not copy real company records.

1. Sign in as each synthetic account and compare sidebar entries to its effective grants. Confirm no duplicate entries or empty HRMS/Project Management groups.
2. Open My Attendance, My Leave, Holidays and My Tasks from the main sidebar independently. Confirm a holiday-only member loads company holidays without leave access, and a task-only member has no Project Management group.
3. Open Attendance Management and Leave & Holidays with view-only grants. Confirm read-only data loads and write controls are absent. Check corresponding write APIs still reject missing manage grants.
4. Open unauthorized feature URLs directly and confirm denial. Disable/uninstall each module and remove entitlement in separate QA cases; confirm sidebar and direct URLs close. Re-enable and confirm recovery.
5. Change grants while a page is open. Confirm affected links disappear and guarded routes close. Switch between QA companies and confirm the old company's navigation and holiday/task data do not persist.
6. Check administrator pages and existing `/hrms`, project, employee and task detail bookmarks. Confirm the main Overview widgets still follow Phase 1 rules.
7. Check narrow and wide layouts, keyboard operation of groups, collapse/expand behavior, and active highlighting on self-service, management and detail routes.

## Working tree and scope boundaries

Before Phase 2, `SidebarGroup.tsx`, `ProjectDetailsPage.tsx`, a `DashboardLayout.tsx` hunk removing `defaultPath`, and untracked `permission-navigation-audit.md` were already present. Phase 2 overlaps `SidebarGroup.tsx` and `DashboardLayout.tsx`. Their pre-existing `defaultPath` removal and expandable group behavior are preserved in the working tree and excluded from the Phase 2 commit through index-only staging. The Project Details edit and audit file were not changed by Phase 2. No permissions, role grants, models, migrations, backend authorization or data scopes were changed. Phase 3 was not started.
