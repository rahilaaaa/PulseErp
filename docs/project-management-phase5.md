# Project Management — Phase 5: Overview, Calendar, Reports, Reminders and Lifecycle

This document describes what Phase 5 implements and how it is verified. Behaviour that is not implemented is listed under Known limitations and is not described as available.

## Architecture

Controller → Service → Repository, unchanged from earlier phases.

- `controllers.py` — thin DRF views. Each view declares `module_key` and `HasProjectManagementPermission`, and delegates to services.
- `services/monitoring.py` — read-only figures for overview, project progress, calendar, workload and reports. Every figure is computed from the caller's visible task and project sets (`Scope`).
- `services/projects.py` — `complete_project` and `archive_project`, under the global lock order Project → Task → Submission.
- `services/reminders.py` — deadline reminder job. Invoked by the Celery task in `tasks.py`.
- `repositories.py` — aggregate and filter queries. Task aggregates are computed over `Task.objects.filter(pk__in=…)` so that `Exists` filters on the outer table resolve.
- `dates.py` — company-local dates from `Company.timezone` (IANA, default `UTC`). Upcoming means the next 7 days.
- `apps/company_modules/services/availability.py` — `module_available_for_company`, the module availability check shared by request permissions and background jobs.

## Task buckets and metrics

Task statuses are unchanged: `todo`, `in_progress`, `in_review`, `completed`, `cancelled`. Phase 5 does not add statuses. The dashboard partitions tasks into buckets:

| Bucket | Definition |
| --- | --- |
| `todo` | status `todo` ("pending" in the UI) |
| `in_progress` | status `in_progress` with no requested-changes review |
| `in_review` | status `in_review` (awaiting review) |
| `changes_requested` | status `in_progress` with a `changes_requested` review |
| `completed` | status `completed` |
| `cancelled` | status `cancelled` |

Overdue and upcoming are date overlays on open tasks (not `completed` or `cancelled`):

- Overdue: `due_date < company today`.
- Upcoming: `company today <= due_date <= company today + 7 days`.

Progress is `completed / (total − cancelled) × 100`, rounded, and 0 when there are no eligible tasks. In-review tasks are not completed.

## Visibility scope and `task_scope`

Figures follow the caller's task visibility (`own`, `project`, `all`). A caller with restricted visibility sees counts for their visible tasks only. Such payloads carry `task_scope: "visible"`; callers with `tasks.view_all` get `task_scope: "all"`. The label appears on the overview, project progress, task-status report and project-progress report.

Hidden task counts are never returned. Member workload in project progress is returned only when the caller has `workload.view` or manages the project.

## Project lifecycle

| Action | From | Rule |
| --- | --- | --- |
| Complete (`projects.complete`) | `active`, `on_hold` | Refused while any task is not completed or cancelled, or any submission is awaiting review. Zero tasks is allowed. Sets `completed_at`. Audit `project.completed`. |
| Archive (`projects.archive`) | `completed`, `cancelled` | Status change only. No data is deleted. Audit `project.archived`. |

Archived projects are read-only: no project edits, member changes, or task creation. Completed projects lock membership changes. Both transitions take the project lock first. `start_task` and `reopen_task` also lock the project before the task, so completion and task transitions cannot interleave.

## Deadline reminders

- Schedule: Celery beat `project-management-deadline-reminders`, every 30 minutes (`config/settings.py`).
- Setting: `PROJECT_MANAGEMENT_DEADLINE_REMINDER_LEAD_DAYS` (default 1).
- Eligibility: the company has Project Management installed, enabled and entitled; the project is `active` or `on_hold`; the task is not `completed` or `cancelled`; the assignee is an ACTIVE company member with an active user; and the assignee is an active project member.
- Events: `project_management.task.due_soon` and `project_management.task.overdue`. Not mandatory; email is off by default; visibility follows `tasks.view_own`.
- Ledger: `TaskDeadlineReminder` (table `pm_task_deadline_reminders`) with a unique constraint on task, kind, period date and recipient membership. Due-soon reminders are keyed by due date, so one per due date. Overdue reminders are keyed by company-local day, so one per day until the task is finished.

Transaction behaviour, per reminder:

1. `get_or_create` on the ledger and `notify(...)` run in one `transaction.atomic()` block.
2. If `notify` fails, the ledger row rolls back with it. The reminder is retried on the next run and sent once.
3. A concurrent duplicate run resolves through the unique constraint and sends nothing new.
4. In-app persistence is committed with the ledger. WebSocket push runs after commit. Email rows are written to the durable outbox inside the same transaction (Phase 6), so the email is retried if sending fails. Push failure is logged and does not undo the committed reminder, so it is not resent.

Reassigning a task makes the new assignee eligible. The previous assignee's existing ledger rows remain.

## Permissions

Phase 5 adds `workload.view` (49 Project Management permissions in total). Other Phase 5 permissions: `overview.view`, `calendar.view`, `reports.view`, `projects.complete`, `projects.archive`.

- Permissions are registered from the plugin manifest by `register_plugin_permissions` and are idempotent.
- System roles receive only explicit grants (`ROLE_PERMISSION_MAP`). No Project Management permission is in that map, so no system role receives any Phase 5 permission.
- Existing custom roles are not changed by synchronization.
- Page access is checked by permission. Record access is checked by the scope. Frontend route guards are not security controls.

## Shared module check

`HasInstalledModule` now delegates to `module_available_for_company`. The logic is unchanged: the same three checks (catalog availability, company installation and enablement, entitlement) run in the same order. The extraction exists because the reminder job runs without a request and needs the same check. HRMS and other modules use the same function with their own keys, and their tests pass.

## API endpoints (Phase 5)

Base path: `/api/plugins/project-management/`.

| Method | Path | Permission |
| --- | --- | --- |
| GET | `overview/` | `overview.view` (or project-view permissions for counts only) |
| GET | `projects/<id>/progress/` | any task view permission |
| POST | `projects/<id>/complete/` | `projects.complete` |
| POST | `projects/<id>/archive/` | `projects.archive` |
| GET | `calendar/?start=&end=` | `calendar.view` (maximum 62 days) |
| GET | `workload/` | `workload.view` |
| GET | `reports/project-progress/` | `reports.view` |
| GET | `reports/task-status/` | `reports.view` |
| GET | `reports/employee-workload/` | `reports.view` and `workload.view` |
| GET | `reports/overdue-tasks/` | `reports.view` |
| GET | `reports/submissions/` | `reports.view` |

All list endpoints paginate. Invalid dates and inverted ranges return 400.

## Database schema

Migration `pulse_plugin_project_management.0007_deadline_reminders_and_monitoring_indexes` (additive only):

- New table `pm_task_deadline_reminders` with a foreign key to `pm_tasks` (PROTECT), a unique constraint `pm_deadline_reminder_unique`, and an index on `task_id`.
- Index `pm_task_assignee_due_idx` on `pm_tasks (assignee_membership_id_snapshot, due_date)`, for workload and assignee-scoped due-date queries.
- Index `pm_submission_status_time_idx` on `pm_task_submissions (status, submitted_at)`, for the submission report date range.

The migration was rehearsed on a restored copy of `pulse` and then applied to `pulse`. The schema was diffed against the rehearsal copy. The diff contained only these additions, plus a formatting-only re-rendering of the existing `pm_task_status_valid` check expression after the dump round-trip. Reverse migration is not part of the rollout.

## Verification

- Monitoring: `tests/test_monitoring.py`.
- Lifecycle and archiving, including concurrent completion against task transitions: `tests/test_lifecycle.py`.
- Reminders: eligibility, deduplication, timezone, preferences, failure isolation, overlapping runs, notification failure rollback and post-commit delivery failure: `tests/test_reminders.py`.
- Permissions, tenant isolation, workload access, module-disabled access, query budgets and `task_scope` labelling: `tests/test_permissions_and_budgets.py`.

Query budgets are measured, not assumed: read endpoints issue the same number of queries with 2 and 12 projects, each with 2 tasks and a distinct assignee.

Reminder processing issues a fixed number of candidate queries per company, plus a ledger insert and a notification per reminder. Its cost grows with the number of reminders sent, as intended.

## Known limitations

- Email delivery was enqueued after commit with no retry. Phase 6 replaces this with a durable email outbox (see `project-management-phase6.md`). SMTP delivery is at-least-once, not exactly-once.
- Email deduplication for recipients with in-app notifications disabled was a Phase 5 limitation. Phase 6 keys the outbox per recipient, so it is resolved (see `project-management-phase6.md`).
- Workload "assigned projects" counts active memberships among projects the caller can see.
- Query budgets are measured on small datasets. Index benefit has not been measured on production-scale data.
- Malware scanning of evidence was not implemented in Phase 5. Phase 6 adds ClamAV scanning with fail-closed rules and records real-daemon integration results in `project-management-phase6.md`.
- Frontend lint reports warnings for `setState` at the start of data-loading effects in the Calendar, Reports and My Tasks pages. The same pattern is used across the existing codebase.

## Manual acceptance checklist

- Overview: metrics for a project with tasks, with no tasks, and with only cancelled tasks.
- My Tasks: each bucket tab, filters, sorting, paging, Start action.
- Calendar: month navigation, today highlight, filters, click-through to Task Details.
- Reports: each tab's filters, paging, date-range validation, and hidden workload tab without `workload.view`.
- Project Details: progress panel, member workload visibility, Complete (blocked and allowed cases), Archive, read-only notices.
- Unauthorized and module-disabled routes.
