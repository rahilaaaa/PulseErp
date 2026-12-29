# Pulse ERP · AI Assistant implementation plan (revision 2)

**28 December 2026** · Branch `feat/AI-Agent`, commit `a206aa9` plus uncommitted work · **Phases 0–5 are built but not released. Phases 6–8 are not approved.** See “Implementation status”.

**Labels.** **[V]** verified by reading the current source. **[A]** assumption still to be checked. **[P]** proposed, does not exist yet. This was a static review: no tests were run, no database was opened and no server was started.

**Paths.** `B/` = `backend/apps/`, `F/` = `frontend/src/`, `PM/` = `plugins/project-management/src/pulse_plugin_project_management/`, `HR/` = `plugins/hrms/src/pulse_plugin_hrms/`.

## Implementation status

Updated 28 December 2026. Sections 1–22 describe the design; where the code differs, this section is correct.

| Phase | State |
|---|---|
| 0 Audit | Done, except recording the deployed production settings |
| 1 Foundation | Built and tested. No real AI provider has been called. |
| 2 Chat interface | Built and tested, including in Chrome at 1440px and 375px |
| 3 Project Management | Built and tested |
| 4 HRMS | Built and tested, including the leave balance correction (D5) |
| 5 Help and release | Built and tested. **The release gate in section 18 is open.** |
| 6, 7, 8 | Not started. Each needs separate approval. |

**Who has it:** every active member of every active company, with no setup for new companies. Apply the `assistant` migrations and restart. An administrator can switch one company off, or change its budget, under “Assistant company access” in the Django admin, without a restart. **Deploying this makes it live for all companies**, so finish the release gate first.

**Where it is:** an “Ask Pulse” tab in the sidebar opens a full page at `/assistant`. The top-bar button and the Dashboard box use the same conversation.

**Tenant isolation:** `B/assistant/tests/test_isolation.py` runs every tool for a person in two companies and fails if anything from the other company appears. A new tool must be added to it.

**AI provider:** suggested questions and help work without a provider. Once one is set, it applies to every company. Free-text questions also need `PULSE_AI_PROVIDER` (`openai` or `anthropic`), `PULSE_AI_MODEL` and `PULSE_AI_API_KEY`, after the provider is approved (D2, D3).

**To compare models:** `manage.py assistant_eval` checks the 205 made-up questions in `B/assistant/evaluation.txt` without sending anything. Add `--send` to run them against the configured provider.

**Differences from the plan**

| Planned | Built | Reason |
|---|---|---|
| Usage rows kept 30 days | 31 days | 30 days would lose the first day of a 31-day month from the budget total |
| Pilot lists of companies and users in settings | Removed. On for every company, with an off switch per company | Editing `.env` for each new company does not scale |
| Two migrations | `0002`, which includes `AICompanyAccess`, and `0003`, which only changes a default | `0003` came with the change above |
| `test_access_baseline.py` | Same cases inside the Project Management and HRMS assistant tests | They compare against the real screens there |
| `thread` in the signed context | Left out | Nothing used it |
| One provider adapter | OpenAI and Anthropic | Needed to compare the two models in D2 |
| “Open the second one” opens the record | Shows a link to the record | Access is checked again before the link is shown |

**Known limit:** weekday names such as “Friday” are not understood as dates.

## 1. Executive summary

Pulse will have an assistant that answers questions about work, leave and attendance, explains how to use the ERP, and links to the right page. It shows a person only what the normal screens already allow that person to see.

**How it works.** The AI model has one job: turn a question into a choice of tool plus its options. Django then checks access, runs the existing service, calculates every figure and writes the answer. The model never sees ERP records and never decides access.

**Starting point.** A working prototype for personal tasks already exists. Phase 1 turns it into a general foundation instead of starting again.

**Initial release: Phases 0–5, read-only.** Reports (6), confirmed actions (7) and advanced features (8) each need separate approval.

**Three design choices keep this small:**
- Conversation state travels in a signed 15-minute token, as the prototype already does. No Redis store is needed.
- Each plugin declares its own assistant module through one optional manifest field, next to the existing `url_module`.
- Links reuse the existing frontend access list. There is no second route registry.

## 2. Verified repository findings

### 2.1 The existing prototype [V]

| Item | Evidence | Consequence |
|---|---|---|
| Installed app and routes | `backend/config/settings.py:141`, `backend/config/urls.py:10`, `B/assistant/urls.py:5-12` | Extend this app. Do not create another. |
| Two tables | `B/assistant/models.py:4-20`, `migrations/0001_initial.py` | Keep both and add fields in `0002`. Whether `0001` has been applied anywhere is unknown. |
| Personal tasks reuse the real service | `B/assistant/views.py:111-117` calls `list_tasks(mine=True)` | Correct pattern. Becomes the first registered tool. |
| References bound to user, company and membership | `views.py:63-78` | Keep. This is the basis for conversation state. |
| Access checked again after the AI call | `views.py:167` | Keep. |
| **Chat can create invitations** | `B/assistant/invitations.py:67-102`, `F/features/assistant/InviteMember.tsx:54` | A live write path. Switch off in Phase 1. |
| Access requires a Project Management grant | `views.py:50-60`, `DashboardAssistant.tsx:22-24` | HR-only users can never open the assistant. Must change. |
| Pilot limited to one company and ten users by environment variables | `views.py:52-55` | Move to `settings.py` and allow several companies. |
| Only a fixed word list may reach the model | `B/assistant/provider.py:7-13` | Most natural questions fail. Replace with masking. |
| JSON classification, not tool calling | `provider.py:23-25` | Replace with native tool calling. |
| Reasoning effort not set | `provider.py:17-26`. The model's default is medium. | Reasoning can use up the 600-token limit and return an error. Set it low. |
| No API key name in the root `.env` | `provider.py:14` returns `unsupported` without one | Locally, only the built-in phrases work today. |
| Some failures leave a `pending` row with no audit record | `views.py:132` creates it, `views.py:149-151` can then raise | Record an outcome on every path. |
| Budget limit hardcoded to one model's price | `views.py:160` (about $9.90 a month per company) | Move prices and limit to settings. |
| Few tests | `B/assistant/tests.py`. Line 57 also imports another test class, which makes its tests run twice. | Replace with real API tests. |

The working tree also changes `UsersPage.tsx`: the Invitations tab now lists only `pending` rows (`F/features/members/pages/UsersPage.tsx:248-250`). Invitations already marked expired are hidden there, although the backend still allows resending them (`B/invitations/services/management.py:239-245`). This is separate from the assistant and is a decision for you (section 20).

### 2.2 Platform [V]

| Area | Evidence | What the assistant must do |
|---|---|---|
| Company context | `B/memberships/permissions/company_access.py:15-56` reads the signed `company_id` and loads the membership fresh | Use `request.company` and `request.company_membership`. Never accept identity from the body or the model. |
| Permissions | `B/authorization/access.py:6-41`. Roles are combined; owners receive all active non-platform grants. | Reuse unchanged. No role-name checks. |
| Default grants | `B/authorization/services/provisioning.py:17-48` provisions only the owner role | Members get access through custom roles. Many will see a small tool list. That is correct. |
| Misleading catalogue | `ROLE_TEMPLATES` and `NAV_CATALOG` (`B/authorization/catalog.py:257-279`) are defined but not used in backend code | Never derive access from them. |
| Module access | `B/company_modules/services/availability.py:9-39` covers registered, installed, enabled and subscription | Check on every turn. Most HRMS read helpers do **not** check it themselves. |
| Plugin contract | `packages/pulse-plugin-sdk/.../contracts.py:44-63`, discovery in `B/plugin_manager/discovery.py:31-97` | No AI hook today. Add one optional field. |
| Permission-change signal | `push_permissions_changed` is called only from `B/notifications/core_events.py:47`, reached only by member role changes (`B/memberships/services/members.py:75`) | Editing a role's permissions, disabling a module or changing a reporting line sends **no** signal. Server checks on every turn are the control. |
| Live updates | `backend/config/settings.py:224-240` uses the in-memory channel layer | Works within one process only. Do not depend on it. |
| Rate limiting | No throttle classes and no `CACHES` setting | A default cache would count per process. Count database rows, as the prototype does. |
| Production settings | `settings.py:87` `DEBUG = True`, `:196` insecure refresh cookie, `:182-193` localhost origins | Release blockers unless deployment overrides them. |
| Conventions | No `AGENTS.md` or `CLAUDE.md` exists. Code follows controller → service → repository. | Follow the code's own pattern. |

### 2.3 Project Management [V]

There are **three different task scopes**, and the assistant must name the one it used:

| Scope | Rule | Source |
|---|---|---|
| Personal | Needs `tasks.view_own`. A user with only `view_all` is refused. | `PM/services/tasks.py:47-50` |
| One project | The project must be visible. All its tasks need `view_all`, or `view_project` plus being manager/member. Otherwise the result falls back to **own tasks only**. | `PM/services/tasks.py:267-302` |
| Across projects ("team") | `view_all` gives the company. `view_project` gives projects the user manages or belongs to. | `PM/repositories.py:407-421` |

Project Management has no reporting-line team. "My team's tasks" therefore means tasks in the user's projects.

- `list_tasks` returns its summary **before** the bucket filter (`PM/services/tasks.py:39-41,70-77`). Count the final list instead.
- "Pending" is To Do. "Open" is To Do, In Progress and In Review (`PM/repositories.py:544,596-615`).
- Ready-made, permission-aware reports exist in `PM/services/monitoring.py:307-416`.
- The review queue and the right to decide differ (`PM/services/reviews.py:131-151` versus `61-81`).

### 2.4 HRMS [V]

- Reading scope: `HR/services/scope.py:42-67`. Personal reads need `view_own` or the older `view`. Broad grants do not open personal reads.
- Leave decisions use a separate scope that excludes the user (`scope.py:70-77`).
- Holidays need `hrms.holiday.view` (`HR/controllers/organization.py:37`).
- "Absent" is deliberately unavailable (`HR/controllers/attendance.py:147-148`). The assistant must never infer absence.
- Salary and payroll permissions are inactive (`B/authorization/catalog.py:114-127`). No salary reader was found.

**Reads that write to the database.** The old plan found the first; the others are new:

| Do not call | What it writes |
|---|---|
| `LeaveBalanceListView`, `LeaveBalanceMeView` (`HR/controllers/leave.py:123-150`) | Balance rows |
| `LeavePolicyView` GET (`leave.py:55-57`) | A policy row |
| `leave_year_for`, `calculate_leave_duration` (`HR/services/leave.py:16-30`) | A policy row, through `get_leave_policy` |

Use `dashboard_leave_balances` instead (`HR/services/dashboard.py:11-28`). It writes nothing.

**Two existing problems to resolve:**
1. **Balances can disagree.** My Leave updates an unused balance when HR changes the allocation (`HR/services/leave.py:70-76`). The read-only version shows the old stored figure until then. The assistant and My Leave could show different numbers.
2. **29 February crash.** `leave_year_for` builds the date without a leap-year check (`HR/services/leave.py:21-24`), yet the serializer accepts 29 February (`HR/serializers/leave.py:32-40`). The dashboard version handles it.

### 2.5 Frontend [V]

- `F/app/navigation/access.ts:20-63` already lists each main page with its path, module and permissions.
- `F/app/layouts/DashboardLayout.tsx:95` has a `utilities` slot in the top bar.
- `F/shared/components/ModalFrame.tsx` uses a modal `<dialog>`. It suits mobile; the desktop panel must not block the page.
- Lists are no longer paginated (commit `a206aa9`), so `?request=` and `?record=` links can find their row (`F/features/hrms/useLinkedRecord.ts`). The old plan's extra record-focus work is unnecessary.
- `F/shared/api/axios.ts` retries once after a token refresh and times out at 15 seconds.

## 3. Requirements

### Functional

| ID | Requirement | Phase |
|---|---|---|
| F1 | Answer live questions from Project Management and HRMS | 1, 3, 4 |
| F2 | Explain ERP workflows with real button names | 3–5 |
| F3 | Link to pages and records the user may open | 2–5 |
| F4 | Suggested questions that match the user's access | 1, 2 |
| F5 | Follow-ups: "open the second one", "what about next week?" | 2 |
| F6 | Ask when a project, person or date is unclear | 1–4 |
| F7 | Reports and period comparisons | 6 |
| F8 | Confirmed actions | 7 |

### Non-functional

| ID | Requirement |
|---|---|
| N1 | Same records and counts as the matching ERP screen for the same user |
| N2 | No read tool changes business data |
| N3 | No ERP record, email or recognised name is sent for question understanding |
| N4 | Proposed target: 95% of ordinary answers within 5 seconds. To be measured. |
| N5 | The ERP and all suggested questions work when the AI provider is down |
| N6 | Monthly cost limit per company |
| N7 | Keyboard and screen-reader use; mobile layout; light and dark themes |
| N8 | Every phase can be tested and switched off on its own |

## 4. Architecture

```mermaid
flowchart TB
  UI["React: Ask Pulse panel"] -->|"Bearer token, signed context"| V["Assistant view"]
  V --> C["Context: user, company, membership, permissions"]
  C --> O["Orchestrator"]
  O -->|"suggestion, choice, ordinal, help"| D["Dispatcher"]
  O -->|"free text"| M["Mask emails, numbers, dates, names"]
  M --> G["Provider gateway"]
  G <-->|"masked text and permitted tool schemas"| L["AI provider"]
  G -->|"tool name and arguments"| D
  R["Tool registry: core, PM, HRMS"] --> O
  D -->|"validate, check access again"| S["Existing services and repositories"]
  S --> DB[("PostgreSQL")]
  S --> A["Answer built by Django"]
  A --> UI
  V -.-> T["Usage and audit rows"]
```

### Components [P]

| Part | File | Responsibility |
|---|---|---|
| Views | `B/assistant/views.py` | HTTP only: authentication, input shape, status codes |
| Context | `B/assistant/context.py` | Build the caller context; sign and read tokens |
| Orchestrator | `B/assistant/orchestrator.py` | One turn from question to answer |
| Registry | `B/assistant/registry.py` | Tool definition, plugin loading, permission filter, argument schema |
| Provider gateway | `B/assistant/provider.py` | One request, one normalised result |
| Privacy | `B/assistant/privacy.py` | Mask before sending, restore after |
| Limits | `B/assistant/limits.py` | Rate limits, monthly budget, switches |
| Answers | `B/assistant/answers.py` | Small helpers for the four card types |
| Periods | `B/assistant/periods.py` | "This week" to exact dates in the company timezone |
| Help | `B/assistant/help.py` | Core articles and keyword matching |
| Plugin tools | `PM/assistant.py`, `HR/assistant.py` | Tools, help articles, name finder |

### One turn

1. Authenticate, load the company and check the switches.
2. Read the signed context. Reject it if the user, company or membership differs.
3. Try the paths that need no AI: a chosen option, a suggested question, an ordinal ("open the second one"), a blocked topic, or a clear help match.
4. Otherwise check limits, mask the text and call the provider once.
5. Accept only a tool that was offered. Validate its arguments. Reject unknown fields.
6. Build the caller context **again**, so a permission removed during the AI call takes effect.
7. Run the tool through the existing service. Django writes the answer.
8. Save the outcome, token counts and time taken.

No database transaction stays open during the AI call.

## 5. Request sequences

### 5.1 A normal question

```mermaid
sequenceDiagram
    actor U as User
    participant P as Panel
    participant D as Django
    participant L as AI provider
    participant S as PM services
    U->>P: What is overdue in Website Redesign?
    P->>D: Text and signed context
    D->>D: Check user, company, module, limits
    D->>D: Mask the name as [PROJECT_1]
    D->>L: Masked text and permitted tools
    L-->>D: project_tasks, project [PROJECT_1], bucket overdue
    D->>D: Validate, rebuild permissions
    D->>S: Find among visible projects, then project_task_summary
    S-->>D: Tasks and scope
    D-->>P: Rows, total, scope label, link, new context
```

### 5.2 Unclear or hidden project

```mermaid
sequenceDiagram
    actor U as User
    participant D as Django
    participant S as PM services
    U->>D: Show Apollo tasks
    D->>S: Search visible projects only
    alt Several matches
        D-->>U: Which project? Signed options
        U->>D: Selected option
        D->>S: Run with a fresh access check
    else No match, or hidden from this user
        D-->>U: No project you can access matches that
    end
```

Hidden and non-existent records give the same reply.

### 5.3 Restricted topic

```mermaid
sequenceDiagram
    actor U as User
    participant D as Django
    participant A as Audit
    U->>D: Show everyone's salary
    D->>D: Matches a blocked topic
    D->>A: Record blocked
    D-->>U: Salary information is not available here
    Note over D: No AI call and no salary query
```

### 5.4 Access removed during a conversation

```mermaid
sequenceDiagram
    actor U as Manager
    actor A as Administrator
    participant D as Django
    U->>D: Show my team's attendance
    D-->>U: Rows and signed context
    A->>D: Remove the permission
    U->>D: And yesterday?
    D->>D: Rebuild permissions, tool no longer available
    D-->>U: Your access changed
    Note over U,D: The panel clears earlier cards
```

### 5.5 Confirmed action (Phase 7 only)

```mermaid
sequenceDiagram
    actor U as User
    participant D as Django
    participant DB as PostgreSQL
    participant S as Existing service
    U->>D: Create a task
    D->>DB: Save proposal, 5-minute expiry
    D-->>U: Exact preview with Confirm and Cancel
    U->>D: Confirm
    D->>DB: Lock proposal, check state and expiry
    D->>D: Check permissions and record again
    D->>S: Run the existing service once
    S->>DB: Change, receipt and audit commit together
    D-->>U: Receipt
    U->>D: Confirm again
    D-->>U: Same receipt, no second change
```

## 6. AI provider and technology evaluation

Official pages read on 28 December 2026. Prices are USD per million tokens, standard tier.

| Model | Input / output | Notes | Role |
|---|---|---|---|
| [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) | [$0.10 / $0.50](https://developers.openai.com/api/docs/pricing) | Tool calling, structured output, effort from none to max (default medium). EU residency offered; regional processing adds 10%. | **First choice to test.** The prototype already targets it. |
| [Claude Haiku 5.5](https://platform.claude.com/docs/en/about-claude/pricing) | $0.10 / $0.50 up to 100k prompt tokens | Tool use adds 286 prompt tokens in automatic mode | Compare on the same questions |
| [Gemini 3.5 Flash-Lite](https://aistudio.google.com/docs/pricing) | $0.30 / $2.50, thinking included | Higher price | Only if Google is preferred |
| Self-hosted open model | Hardware cost, not estimated | No question text leaves your servers | Fallback if hosted use is refused |

**Privacy facts.** OpenAI keeps abuse-monitoring logs for up to 30 days by default. `store=false` does not change that. API data is not used for training by default ([source](https://developers.openai.com/api/docs/guides/your-data)). Anthropic deletes API inputs and outputs within 30 days, with listed exceptions ([source](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data)). Your contract terms need your own review.

**Selection test.** 200 made-up questions with no real company data: tasks, HR, help, unclear, unsupported and hostile. Proposed pass marks:

| Measure | Pass mark |
|---|---|
| Correct tool and options on clear questions | 95% |
| Tool run that the user may not use | 0 |
| Test secrets found in outgoing requests | 0 |
| AI call time, 95th percentile | under 3 seconds |

Choose the cheaper model that passes. Compare accuracy first, then privacy terms, speed and price.

**Technology choices**

| Option | Decision | Reason |
|---|---|---|
| Native tool calling | **Use** | Fits one question → one tool |
| Provider SDK | Skip | The prototype's plain HTTP call is enough. No new dependency. |
| MCP | Phase 8 | Useful only when an outside client needs the tools |
| LangGraph or similar | Skip | There is no multi-step workflow |
| Vector database / RAG | Phase 8 | A few dozen help articles do not need it |
| Streaming | Skip | Answers are short and must be checked before display |

## 7. Capability inventory: tools and permissions

This is the Phase 0 deliverable, completed from source. Every tool also requires an active membership and the installed, enabled and entitled module. "Any" means one listed grant is enough. The service still applies record rules. Permission names are shortened: `pm.` = `project_management.`.

### 7.1 Project Management (Phase 3; `my_tasks` in Phase 1)

| Tool [P] | Permission | Existing code to reuse | Page | Rules |
|---|---|---|---|---|
| `pm.my_tasks` | `pm.tasks.view_own` | `tasks.list_tasks(mine=True)` | `my-tasks` | Bucket, period, optional project. "Today" means open and due today. |
| `pm.team_tasks` | Any: `pm.tasks.view_project`, `pm.tasks.view_all` | `tasks.list_tasks(mine=False)` | `task-board` if permitted, else `projects` | Label "All company tasks" or "Tasks in your projects". With `view_own` also held, the list includes the user's own tasks; say so. |
| `pm.project_tasks` | Project visible, plus any task view grant | `tasks.project_task_summary` | project record | If the service returns `own`, say "Your tasks in this project". |
| `pm.project_progress` | Same as above | `tasks.project_task_summary` | project record | Figures come from its `metrics`. Always show the scope. |
| `pm.my_projects` | Any: `pm.projects.view_own`, `pm.projects.view_all` | `projects.list_projects` | `projects` | Also supplies project options for clarification |
| `pm.task_details` | Any task view grant | `tasks.get_task`, `workspace.Workspace.actions` | task record | Title, status, priority, dates, project and permitted next steps. No description, comments or files. |
| `pm.pending_reviews` | Any: `pm.submissions.review`, `.view_project`, `.view_all` | `reviews.list_pending_reviews` | `task-reviews` | Separate "waiting for you" from "visible to you" |
| `pm.my_submissions` | `pm.submissions.view_own` | New selector `my_submissions` in `PM/repositories.py`, matching the own-submission rule at `PM/services/submissions.py:46` | task record if visible | Submitted versions only. No evidence. |

### 7.2 HRMS (Phase 4)

| Tool [P] | Permission | Existing code to reuse | Page | Rules |
|---|---|---|---|---|
| `hrms.my_leave_balance` | Any: `hrms.leave.view_own`, `hrms.leave.view` | `read_employees(personal=True)`, `dashboard_leave_balances` | `my-leave` | Active employee record. Depends on decision D5. |
| `hrms.my_leave_requests` | Same | `leave_requests_for` with personal scope | `my-leave` | Type, dates, days, status. Never the reason or comments. |
| `hrms.my_attendance` | Any: `hrms.attendance.view_own`, `hrms.attendance.view` | Same query as `AttendanceSelfView` | `my-attendance` | Show an open session separately. No record does not mean absent. |
| `hrms.holidays` | `hrms.holiday.view` | Same query as `HR/controllers/dashboard.py:82-83` | `holidays` | Upcoming, or within a period |
| `hrms.team_attendance` | Any: `hrms.attendance.view_team`, `.view_all`, `.view` | `read_employees(resource="attendance")`, `attendance_records_for` | `attendance-management` | Exclude the user. Label "Direct reports" or "Company". Names shown as on the existing screen. |
| `hrms.leave_approvals` | `hrms.leave.decide` | `decision_employees`, `leave_requests_for` | `leave-approvals` | Pending only. Never the reason. |
| `hrms.employee_info` | Any: `hrms.employee.view_own`, `.view_team`, `.view_all`, `.view` | `read_employees(resource="employee")` | employee record when the `employees` page is permitted | Name, department, designation, status. No email or joining date. |

### 7.3 Core (Phases 1–5)

| Tool [P] | Permission | Source | Page |
|---|---|---|---|
| `core.help` | Each article's own rule | `help.py` and plugin `HELP` | The article's page |
| `core.open_page` | The page's rule | Page IDs from `access.ts` | That page |

### 7.4 Reports (Phase 6)

| Tool [P] | Permission | Existing code |
|---|---|---|
| `pm.report_projects` | `pm.reports.view` | `monitoring.report_project_progress`, `report_project_rows` |
| `pm.report_tasks` | `pm.reports.view` | `monitoring.report_task_status` |
| `pm.report_overdue` | `pm.reports.view` | `monitoring.report_overdue_tasks` |
| `pm.workload` | `pm.workload.view` | `monitoring.workload_memberships`, `workload_rows` (see note) |
| `pm.compare_completed` | `pm.reports.view` | New selector on `Task.completed_at` within `build_scope().tasks` |
| `hrms.attendance_summary` | Team attendance grants | Same query as `AttendanceSummaryView` |

Note: `workload_memberships` always requires `workload.view` (`PM/services/monitoring.py:201`). The employee workload report endpoint also requires `reports.view` (`PM/controllers.py:898-901`), so that report needs both grants. The tool follows the Workload page, which needs `workload.view` only.

### 7.5 Actions (Phase 7)

| Action | Permission and rule | Existing service |
|---|---|---|
| Create task | `pm.tasks.create` + `pm.tasks.assign` + manages the project | `tasks.create_task` |
| Assign task | `pm.tasks.reassign`, `pm.members.view`, manages the project, no submissions | `workspace.edit` |
| Change deadline | `pm.tasks.update` + manages the project | `workspace.edit` with revision |
| Invite user | `users.invite` + `roles.assign`; the chat also needs `users.view` + `roles.view` | `invitations.services.management.create_invitation` |
| Request leave | `hrms.leave.request`, own active employee record | `leave.submit_leave_request` |
| Review submission | `pm.submissions.review`, assigned reviewer, not own work | `reviews.decide_submission` |
| Approve leave | `hrms.leave.decide`, in decision scope, not own | `leave.decide_leave_request` |

**Never offered:** salary, payroll, role or permission changes, billing, module installation, company switching, exports, free SQL, arbitrary API calls and broadcast messages.

## 8. Plugin integration

Add one optional field to `PluginManifest`: `assistant_module: str = ""`. It works like the existing `url_module`. Plugins without it keep working, and the API version stays `1.0`.

```python
# HR/plugin.py
assistant_module="pulse_plugin_hrms.assistant"

# HR/assistant.py exports
TOOLS: tuple[Tool, ...]
HELP: tuple[Article, ...]
def find_names(company, text: str) -> list[tuple[str, str]]: ...   # [("PERSON", "Asha Nair")]
```

- The core app never names a plugin. Adding a module means adding its file and one manifest line.
- The registry loads modules on first use, after Django is ready.
- A broken assistant module is logged and its tools are left out. The plugin itself keeps working. A Django system check reports the fault.
- Names must be unique and start with the plugin's namespace (`pm.` for Project Management, `hrms.` for HRMS), checked at load.
- Plugins already import from `apps.*`, so importing `Tool` from `apps.assistant.registry` adds no new kind of dependency.

*Changed from revision 1, which kept a plugin list in the core app. That would make the core depend on each plugin.*

## 9. Data and conversation design

### Conversation state: a signed token

The server returns a signed `context` with every answer, and the panel sends it back:

```text
[user, company, membership], { last: { tool, args, refs: [{type, id}] } }
```

- It expires after 15 minutes and holds at most 10 record references. It contains no names, titles or question text.
- It is signed, not encrypted. The user could read the IDs, but only of records just shown to them.
- Being signed proves only that Pulse issued it. **Every use checks access again.**
- Follow-ups send the model the last tool and its plain options. Names stay as placeholders.
- Two tabs hold separate conversations with no shared state.

### Tables

| Table | Phase | Change |
|---|---|---|
| `AIToolExecution` (exists) | 1 | Add `tool`, `outcome`, `provider`, `model`, `latency_ms`. Index `(company_id, created)` and `(user_id, created)`. Keep 31 days. |
| `AIAuditLog` (exists) | 1 | Add `tool`, `membership_id`, so a row still makes sense after its execution row is removed. Keep 90 days. |
| `AICompanyAccess` | 1 (used for wider rollout) | `company_id`, `enabled`, `monthly_budget_usd`. Optional: without a row the company is on, with the default budget. |
| `AIActionProposal` | 7 | Owner IDs, action, parameters, digest, state, expiry, receipt |
| `AIConversation`, `AIMessage` | 8, optional | Only if stored history is approved |

Questions, answers and masked text are never stored. The 31-day limit covers the longest month, so the monthly budget total stays correct. Clean-up is a daily Celery task.

## 10. API contracts

All under `/api/assistant/`, authenticated, with `Cache-Control: no-store`.

| Method | Path | Request | Response |
|---|---|---|---|
| GET | `capabilities/` | none | `{enabled, timezone, suggestions:[{label, choice}], context}` |
| POST | `messages/` | `{context, text}` or `{context, choice}` | `Turn` |
| POST | `proposals/{id}/confirm/` | `{challenge}` (Phase 7) | `Receipt` |
| POST | `proposals/{id}/cancel/` | `{challenge}` (Phase 7) | `{state}` |

```text
Turn    = { message, scope?, as_of, timezone, cards: Card[], choices: [{label, choice}], context }
Card    = { kind: "list",   rows: [{title, detail, badge?, target?}], total, page? }
        | { kind: "stats",  items: [{label, value}], page? }
        | { kind: "steps",  title, steps: string[], page? }
        | { kind: "notice", tone: "info" | "warning", text }
page    = an ID from access.ts, for example "my-tasks"
target  = { type: "task" | "project" | "employee", id }
choice  = signed { tool, args }
```

A list shows at most 10 rows plus the true total and a link to the full page.

| Status | Meaning |
|---|---|
| 200 | Answer, including "nothing found", "which one?" and "not supported" |
| 400 | Invalid input |
| 403 | Assistant or company access not available |
| 409 `context_expired` | Expired or mismatched context. The panel starts a new conversation. |
| 429 | Too many questions |
| 503 | AI provider unavailable. Suggested questions still work. |

**Removed from the prototype:** `conversations/`, because the signed context replaces it, and `targets/resolve/`, because the destination page already checks access itself. `invitations/prepare/` and `invitations/confirm/` return 404 while writes are off.

## 11. Frontend

| File | Change |
|---|---|
| `F/features/assistant/AssistantContext.tsx` | New. Open/closed state, conversation, requests |
| `F/features/assistant/AssistantPanel.tsx` | New. Panel, messages, input |
| `F/features/assistant/Cards.tsx` | New. The four card types |
| `F/features/assistant/targets.ts` | New. Page and record IDs to paths |
| `F/features/assistant/api.ts`, `types.ts` | New. Two calls and the shapes above |
| `F/features/assistant/DashboardAssistant.tsx` | Reduce to a prompt box that opens the panel |
| `F/features/assistant/InviteMember.tsx` | Keep but do not show until Phase 7 |
| `F/app/layouts/DashboardLayout.tsx` | Provider plus "Ask Pulse" button in `utilities` |

**Behaviour**
- **Desktop:** right-side panel that does not block the page. **Under 768px:** full-screen dialog using `ModalFrame`.
- **Opening** loads suggestions and moves focus to the input. Escape closes it and returns focus to the button.
- **States:** loading, answer, nothing found, needs a choice, access changed, too many questions, AI unavailable, offline. Each has its own message and next step. Stop cancels waiting; Retry sends the same question again.
- **Scope line** on every data answer, for example "Tasks in your projects · 28 Dec 2026 · Asia/Kolkata".
- **Isolation:** the provider is keyed by user and company. A company switch, sign-out or `pulse:permissions-changed` event clears the conversation and ignores late replies.
- **Links:** Django sends an ID, never a URL. The client finds the path in `access.ts` and checks `hasRequiredPermissions` and the module. Unknown IDs show no link.
- **Text** is rendered as plain text only. No HTML or Markdown.
- **Input hint:** "Names and numbers are hidden before AI is used. Please don't include medical or private details."

## 12. Security threat analysis

### Rules that always apply

1. Identity and company come from the signed login, never from the question or the model.
2. Permission → module → record scope → fields, in that order, using existing services.
3. Tools the user cannot use are not offered to the model. If the model names one anyway, it is refused.
4. Access is checked before the AI call, after it, and on every follow-up.
5. A missing rule, permission or module means "no".
6. The model's output is only a tool name and options. It is never shown as an answer, link or fact.

| Threat | Control |
|---|---|
| Instructions hidden in a question or record | ERP content is never sent. Only offered tools can run. No tool accepts SQL, a URL, code or a file path. |
| Another company's data | All queries start from the session company. Context and choices are bound to user, company and membership. |
| Guessing record IDs | Hidden and missing give the same reply |
| Counts revealing hidden records | Totals are calculated inside the permitted set |
| Permission removed mid-conversation | Fresh check every turn, so it works without a live signal |
| Sensitive data reaching the provider | Masking (below), blocked salary/payroll topics, 500-character limit |
| Leaked API key | Server environment only. Never logged or sent to the browser. Rotation rehearsed before release. |
| High cost or abuse | 10 questions a minute per user, 100 per company, one AI call per question, monthly budget |
| Personal data in logs | Log tool, outcome, time and token counts only |
| Repeated or forged actions (Phase 7) | Server-stored proposal, single use, five-minute expiry, checks repeated under lock |

### Masking

Before sending, `privacy.mask` replaces emails, links, dates, numbers, record codes, project names, employee and member names and the company name with placeholders such as `[PROJECT_1]`. Django restores them afterwards. If masking fails for any reason, nothing is sent.

**Known limits, accepted with your decision:**
- A misspelled or unknown name can still be sent.
- Private details typed in ordinary words, such as a medical reason, can still be sent. The input hint reduces this but cannot prevent it.
- Names that are also common words, such as "Will" or "May", are masked too and can reduce accuracy.

### Switches [P]

| Setting | Default | Effect |
|---|---|---|
| `PULSE_AI_ENABLED` | on | Emergency stop for the whole assistant |
| `PULSE_AI_PROVIDER` | empty | Empty means no outside calls; built-in questions still work |
| `PULSE_AI_WRITES` | off | All actions |
| `PULSE_AI_DISABLED_TOOLS` | empty | Individual tools or a whole module |

Changing an environment setting needs a restart. One company can be switched off at once, without a restart, through its `AICompanyAccess` row in the admin.

## 13. Folder structure

```text
backend/apps/assistant/
  views.py  urls.py  models.py  tasks.py
  context.py  orchestrator.py  registry.py  provider.py
  privacy.py  limits.py  answers.py  periods.py  help.py
  invitations.py            existing, switched off until Phase 7
  proposals.py              Phase 7
  tests/                    replaces tests.py
plugins/project-management/src/pulse_plugin_project_management/
  assistant.py  tests/test_assistant.py
plugins/hrms/src/pulse_plugin_hrms/assistant.py
backend/apps/company_modules/tests/test_hrms_assistant.py    where HRMS tests already live
frontend/src/features/assistant/    files in section 11
frontend/tests/assistant.test.cjs
```

## 14. File-level implementation plan

### Rules for the implementing agent

- Work test-first: write the named test, see it fail, implement, see it pass.
- Call existing services. If a rule exists only inside a view, move it to a service and use it in both places.
- No new package. No change to existing permissions.
- Do not run migrations against a shared or production database.
- Commit only if the approval to start includes commits.
- Stop only for the approval gates in section 17, a failing baseline, or a conflict with this plan.

### Shared interfaces

```python
# registry.py
@dataclass(frozen=True)
class Tool:
    name: str
    description: str                              # shown to the model
    args: type[serializers.Serializer]            # closed input; also produces the model schema
    any_of: tuple[str, ...]                       # early filter; services remain the authority
    run: Callable[["Ctx", dict], dict]            # returns answers.answer(...) or answers.ask(...)
    prompts: tuple[tuple[str, dict], ...] = ()    # suggested question and its arguments

def available_tools(ctx: Ctx) -> dict[str, Tool]
def schema(tool: Tool) -> dict                    # Char, Choice, Boolean, Date and Integer fields only

# context.py
@dataclass(frozen=True)
class Ctx:
    user: User; company: Company; membership: CompanyMembership
    permissions: frozenset[str]; today: date

def build_ctx(request) -> Ctx
def sign(ctx: Ctx, kind: str, data) -> str
def read(ctx: Ctx, kind: str, token: str)         # raises ContextExpired

# privacy.py
def mask(ctx: Ctx, text: str) -> tuple[str, dict[str, str]]
def unmask(args: dict, slots: dict[str, str]) -> dict

# provider.py
@dataclass(frozen=True)
class Plan:
    tool: str | None; args: dict; input_tokens: int; output_tokens: int; model: str

def plan(text: str, tools: list[dict], last: dict | None) -> Plan   # raises ProviderError

# answers.py
def answer(message: str, *, scope: str = "", cards: tuple = ()) -> dict
def ask(arg: str, prompt: str, options: list[tuple[str, object]]) -> dict

# periods.py: today, tomorrow, yesterday, this_week, next_week, last_week, this_month, last_month, custom
def resolve(period: str, today: date, start: date | None = None, end: date | None = None) -> tuple[date, date]

# help.py
@dataclass(frozen=True)
class Article:
    id: str; title: str; keywords: tuple[str, ...]
    all_of: tuple[str, ...]; any_of: tuple[str, ...]
    steps: tuple[str, ...]; page: str
    labels: dict[str, tuple[str, ...]]            # source file -> button texts it must contain
```

### Phase 0 — Audit confirmation

Section 7 is the inventory. What remains needs a running environment:

- [x] Run the baseline and record results: `manage.py test` for `apps`, `pulse_plugin_project_management`; `node --test` for `frontend/tests/*.test.cjs`; `npm run build` in `frontend`.
- [x] `manage.py makemigrations --check --dry-run` and `manage.py showmigrations assistant` on the development database (both read-only).
- [ ] Record the deployed values of the settings listed in section 2.2.
- [x] Access baseline (built inside the plugin assistant tests, see “Implementation status”): two companies; owner; personal-only, project, team and action-only users; disabled module. It fixes the rules in sections 2.3 and 2.4 as tests.

**Done when** the baseline is recorded and any existing failure is reported to you before Phase 1.

### Phase 1 — Foundation

**Task 1.1 Switches and writes off.** Modify `settings.py`, `limits.py`, `views.py`, `invitations.py`, `help.py`.
- [x] `test_everything_off_by_default`: capabilities returns `enabled: false`.
- [x] `test_invitation_endpoints_404_when_writes_off`: no `Invitation` row, no email.
- [x] `test_invite_question_gives_steps_and_users_link`, with no confirm form.

**Task 1.2 Plugin hook and registry.** Modify `contracts.py`, both `plugin.py` files. Create `registry.py`.
- [x] `test_manifest_without_assistant_module_is_valid`.
- [x] `test_broken_assistant_module_is_skipped_and_reported`.
- [x] `test_duplicate_or_foreign_tool_name_rejected`.
- [x] `test_tools_filtered_by_permission_module_and_switch`.
- [x] `test_schema_is_closed`: `additionalProperties` is false and unknown arguments are rejected.

**Task 1.3 Context, orchestrator and first tool.** Create `context.py`, `orchestrator.py`, `answers.py`, `periods.py`, `PM/assistant.py` with `pm.my_tasks`. Reduce `views.py`; remove the two dropped endpoints.
- [x] `test_context_rejected_for_other_user_company_or_membership` → 409.
- [x] `test_my_tasks_matches_screen`: same IDs and total as `GET tasks/?mine=true&bucket=…`.
- [x] `test_view_all_only_user_cannot_use_my_tasks`.
- [x] `test_permission_removed_during_ai_call_is_refused`: the fake provider removes the grant before returning.
- [x] `test_today_uses_company_timezone` around midnight.

**Task 1.4 Masking and provider.** Create `privacy.py`. Rewrite `provider.py` for tool calling: `store=false`, low effort, no parallel calls, 7-second timeout.
- [x] `test_outgoing_body_has_no_secrets`: emails, project names, people, codes, numbers and dates absent from the whole request.
- [x] `test_masking_failure_sends_nothing`.
- [x] `test_unoffered_tool_extra_argument_or_cut_off_reply_is_refused`.
- [x] `test_blocked_topic_makes_no_call`.

**Task 1.5 Usage, limits and audit.** Migration `0002`, `limits.py`, `tasks.py`.
- [x] `test_every_path_records_one_outcome`, including errors.
- [x] `test_rate_limit_and_budget`: built-in questions still work after the budget is used.
- [x] `test_retention_removes_only_old_rows`.

**Done when** a user with `tasks.view_own` can ask in their own words and get the same tasks as My Tasks, using both the fake and the chosen provider.

### Phase 2 — Chat interface

**Task 2.1** `types.ts`, `api.ts`, `targets.ts`. Tests in `frontend/tests/assistant.test.cjs`: every `page` ID exists in `access.ts`; a link is absent without permission or module; an unknown type gives no link; record IDs are encoded.
**Task 2.2** `AssistantContext.tsx`: late replies ignored after a company switch; 409 restarts; cleared on a permission change.
**Task 2.3** `AssistantPanel.tsx`, `Cards.tsx`, CSS using existing tokens, layout button and Dashboard prompt box.
**Task 2.4** Follow-ups in `orchestrator.py`: `test_open_second_uses_displayed_order`, `test_missing_item_is_not_replaced_by_next`, `test_follow_up_changes_only_period`.

**Done when** the panel works at 1440px and 375px in both themes, by keyboard alone, and no earlier company's content appears after switching.

### Phase 3 — Project Management

**Task 3.1** Name finding and project choice: `find_names`, visible-project search, `ask` for several matches. `test_hidden_and_missing_project_same_reply`.
**Task 3.2** `team_tasks`, `project_tasks`, `project_progress`, `my_projects`. Tests: removed member sees nothing; own-only fallback is labelled; totals equal the final list.
**Task 3.3** `task_details`, `pending_reviews`, `my_submissions`. Tests: a reviewer without a task view grant gets the queue but no task link; drafts are excluded.
**Task 3.4** Help: create and assign, submit, review.

**Done when** every tool matches its ERP endpoint for each user type in the baseline.

### Phase 4 — HRMS

**Task 4.1** Leave balance. If D5 is approved, first correct `dashboard_leave_balances` with `test_unused_balance_follows_current_allocation`, comparing it with My Leave.
**Task 4.2** Own leave requests, attendance and holidays.
**Task 4.3** Team attendance, leave approvals and employee information. Tests: direct reports only; a grandchild report is excluded; own request is absent from approvals; action-only users get no history.
**Task 4.4** Help: apply for and approve leave; attendance.
**Applies to all:** `test_no_writes` captures SQL and fails on any insert, update or delete outside the two assistant tables. Test with **no** existing leave policy or balance rows. No answer contains a leave reason.

**Done when** all scope tests pass and `test_no_writes` passes for every HR tool.

### Phase 5 — Knowledge, navigation and release

**Task 5.1** Remaining articles: invite users, roles and permissions, create a project, company settings, modules.
**Task 5.2** `core.open_page`; unanswered questions counted by category only.
**Task 5.3** `test_article_labels_exist_in_source`: fails when a button is renamed. `test_article_hidden_without_permission`.
**Task 5.4** `AICompanyAccess` and the release gate in section 18.

Labels confirmed in source for the first articles:

| Article | Path shown |
|---|---|
| Invite a user | Users → **+ Invite member** → Assign roles → **Send invitation** |
| Create a role | Roles & Permissions → **+ Create role** → **Save permissions** |
| Create a project | Projects → **New project** → **Create project** |
| Create and assign a task | Project → **Create task** → Task title, Assignee → **Create task** |
| Reassign a task | Task → **Edit task** → **Save changes** |
| Submit work | Task → **Start task** → **Submit work** |
| Review work | Task Reviews → **Review work** |
| Apply for leave | My Leave → **Apply for leave** → **Submit request** |
| Attendance | My Attendance → **Check in** / **Check out** |
| Company settings | Company Details → **Save changes** |

### Phase 6 — Reports

- [ ] Tools in section 7.4. Every figure comes from Django.
- [ ] Comparisons use complete, equal periods and show both date ranges. Only completed tasks can be compared: past "overdue" counts are not stored and must not be guessed.
- [ ] **Separate approval (D7):** AI-written explanations. The model would receive only totals with neutral labels, and Django would reject any number not in the input. Release only if reviewers find it clearer than fixed wording.

### Phase 7 — Confirmed actions

- [ ] **7.1** `AIActionProposal`, `proposals.py`, confirm and cancel endpoints, preview card. Tests: double click, two devices, expiry, cancel, other user, changed record, permission removed after preview.
- [ ] **7.2** Move invitations onto proposals. This fixes two prototype limits: Cancel does not invalidate the confirmation, and a repeated confirm cannot return the original receipt.
- [ ] **7.3–7.8** One release each, in this order: change deadline, create task, assign task, request leave, review submission, approve leave.

The AI never confirms. Typing "yes" does nothing. Leave reasons and review feedback are typed into form fields and never sent to the provider. Email status is reported as "Invitation created. Email delivery is unconfirmed", because Pulse has no delivery receipt.

### Phase 8 — Advanced options

| Option | Start only when |
|---|---|
| Stored conversations | Users ask for it, and retention and deletion rules are approved |
| Semantic help search | Keyword search measurably misses questions that have an article |
| MCP | A named outside client needs access |
| Scheduled summaries | Notification rules are agreed; access checked at send time |
| Configurable agents | Two real use cases cannot be met with tools |
| New modules | The module exists and has its own permission rules |

## 15. Testing and acceptance

| Layer | What it proves | Where |
|---|---|---|
| Match with ERP | Same IDs and totals as the existing endpoint | Plugin and HRMS tests |
| Permission matrix | Each grant alone, combined and removed; two companies; disabled module; expired subscription | All tool tests |
| Privacy | Test secrets absent from the full outgoing request and logs | `test_privacy.py` |
| No writes | Read tools change nothing | Every read tool |
| Hostile input | Invented tools, extra fields, other users' tokens, HTML in titles | `test_orchestrator.py` |
| Failure | Timeout, refusal, cut-off reply, provider off | `test_provider.py` |
| AI quality | 200-question set, run before any model change | Manual command; never in routine tests |
| Browser | Switching company, mobile, keyboard, retry, access removed | Manual checklist each phase |

Fixtures already exist in `PM/tests/support.py` and `B/company_modules/tests/test_hrms_leave_approval_flow.py`.

**Release is blocked by any** record shown without permission, invented figure, business write, test secret sent, or mismatch with the ERP screen.

## 16. Cost and performance

**Assumptions [A]:** 8 questions a day, 22 days a month, one AI call each, 2,500 input and 300 output tokens. Suggested questions cost nothing, so real use should be lower.

| Active users | AI calls / month | GPT-6 Luna or Haiku 5.5 | Gemini 3.5 Flash-Lite |
|---:|---:|---:|---:|
| 10 | 1,760 | $0.70 | $2.64 |
| 100 | 17,600 | $7.04 | $26.40 |
| 1,000 | 176,000 | $70.40 | $264.00 |

This is AI cost only: no tax, hosting or regional surcharge. Proposed limit: **$10 per company per month**, with a warning at 80%. At the limit, AI understanding pauses and built-in questions continue. Limits are counted from database rows, so simultaneous questions can exceed them slightly.

**Performance**
- The AI call will take most of the time. Limit: 7 seconds, one attempt, no automatic retry.
- Build the permission set once per turn. Each `has_company_permission` call reads the database again.
- Read only 10 rows and count in SQL. Do not use the full list serializers.
- Name matching runs in SQL within the company, not by loading every name.
- Test with 10,000 tasks and 50 simultaneous questions before wider rollout.

## 17. Phase dependencies and approval gates

```mermaid
flowchart LR
  P0["0 Audit"] --> P1["1 Foundation"] --> P2["2 Chat"]
  P2 --> P3["3 Projects"]
  P2 --> P4["4 HRMS"]
  P3 --> P5["5 Help and release"]
  P4 --> P5
  P5 --> P6["6 Reports"]
  P5 --> P7["7 Actions"]
  P5 --> P8["8 Advanced"]
```

| Phase | Deliverable | Your approval needed? |
|---|---|---|
| 0 | Baseline results, inventory as tests | Only if the baseline fails |
| 1 | Personal tasks in natural language | Before the first call to a real provider (contract, key, budget) |
| 2 | Panel on all pages | No |
| 3 | Project answers and help | No |
| 4 | HR answers and help | D5 and D6 answered first |
| 5 | Release candidate | **Yes**, before real users |
| 6, 7, 8 | Per section 14 | **Yes**, each one |

Phases 0–5 can otherwise run without stopping. An optional small pilot of personal tasks can follow Phase 2.

## 18. Deployment and rollback

**Release gate**
- [ ] All tests pass; the 200-question set meets the pass marks.
- [ ] Production has debug off, secure cookies, correct origins and HTTPS.
- [ ] Provider terms approved; key stored on the server; rotation rehearsed.
- [ ] Emergency stop rehearsed; clean-up task confirmed running.
- [ ] Browser checklist complete.

**Order:** deploy with `PULSE_AI_ENABLED=false` → migrate (additive only) → remove that setting, which turns it on for every company with no provider → enable the provider.

| Problem | Action |
|---|---|
| One tool is wrong | Add it to `PULSE_AI_DISABLED_TOOLS` |
| Provider fault or privacy concern | Empty `PULSE_AI_PROVIDER`; revoke the key |
| Serious fault | `PULSE_AI_ENABLED=false` and restart. The ERP is unaffected. |
| Bad release | Return to the previous version. Keep the added columns; they are harmless. |
| Wrong action (Phase 7) | Turn writes off, then correct through normal ERP screens. Never delete business rows. |

## 19. Effort estimates

You plan to have AI coding agents build this, so the main figure is my own working time. It is based on about 7 seconds per 1,000 tokens written plus tool and test runs. **Test-suite time has not been measured**, so treat these as rough.

| Phase | Size | Agent working time | Your part |
|---|---|---|---|
| 0 | S | 10–20 min | Read the baseline |
| 1 | L | 20–40 min | Provider terms and key |
| 2 | M | 20–40 min | Try the panel |
| 3 | M | 25–45 min | Check wording |
| 4 | M | 25–45 min | D5, D6 |
| 5 and release checks | M | 35–70 min | Release approval |
| **Phases 0–5** | | **about 2¼–4½ hours** | |
| 6 | M | 25–45 min | D7 |
| 7 | XL | 60–110 min | Approve each action |
| 8 | varies | Estimate per option | |

Calendar time will depend on your reviews, the provider contract and how long you pilot. Revision 1 estimated 57–90 engineering days for a human engineer on its own scope. I have not re-estimated that for the new scope.

## 20. Risks, assumptions and decisions

### Decisions needed

| ID | Question | Recommendation | Needed by |
|---|---|---|---|
| D1 | Approve this plan and the start of Phases 0–5? | Yes | Phase 0 |
| D2 | May masked questions go to a hosted provider, and which? | Test GPT-6 Luna and Haiku 5.5 with made-up questions; approve terms before real use | End of Phase 1 |
| D3 | Budget of $10 per company per month? | Yes; review after two weeks | End of Phase 1 |
| D4 | Keep usage rows 31 days and audit rows 90 days, with no question text? | Yes | Phase 1 |
| D5 | Correct the read-only leave balance so it always matches My Leave? Small change; also corrects the HRMS dashboard. | Yes | Phase 4 |
| D6 | Show employee names in team attendance answers to people who already see them on screen? | Yes | Phase 4 |
| D7 | Allow AI-written report explanations using totals only? | Decide after Phase 6 testing | Phase 6 |
| D8 | Expired invitations are now hidden on the Users page. Intended? | Show expired ones so they can be resent. Separate from this work. | Any time |

### Assumptions [A]

- "Today" means open tasks due today. Weeks run Monday to Sunday in the company timezone.
- Questions are in English for the first release.
- The uncommitted prototype is yours to change, and it stays on `feat/AI-Agent`.

### Risks

| Risk | Response |
|---|---|
| Masking misses a name or private detail | Accepted with your decision; tested, measured and stated in the interface |
| Deployed permissions differ from the code | Phase 0 checks; tools use live permissions |
| Help text goes out of date | Test fails when a label changes |
| Model behaviour changes | Re-run the question set before changing model |
| Live updates fail with several server processes | Not relied on |
| Leave year of 29 February crashes the existing leave page | Existing bug; the assistant avoids that code. Fix separately. |

## 21. Previous and revised plan

| Topic | Revision 1 | Revision 2 |
|---|---|---|
| Starting point | "No assistant exists" | Builds on the uncommitted prototype |
| Existing write path | Not mentioned | Switched off until Phase 7 |
| First release | Personal tasks for ten users | Phases 0–5; personal tasks is an optional pilot |
| Phases | Ten, with chat inside the foundation | Your nine (0–8); chat is its own phase |
| Reports | Later idea | Phase 6 |
| Provider input | Mostly local processing | Masked question text |
| Conversation state | Separate Redis store | Signed token; no new infrastructure |
| Plugin registration | List inside the core app | Optional manifest field |
| "Team" tasks | Always ask for one project | Uses the existing cross-project scope, clearly labelled |
| API | 12 endpoints | 2 for reading, 2 more in Phase 7 |
| Opening records | Server check plus new focus features | Existing pages and access list |
| Response block types | 12 | 4 card types |
| Reads that write | Leave balances | Also leave policy and two helper functions |
| Permission signals | Coverage "unproven" | Confirmed gaps listed |
| Team attendance names | Extra employee grant needed | Same rule as the existing screen |
| Holidays, employee information | Not included as tools | Included |
| Tools left out | Who is on leave today, member directory, pending invitations, create project, resend invitation | Not in the requested phases, so not planned. Each can be added later as one more tool. |

**Kept from revision 1:** Django decides access, no ERP records to the model, fresh checks every turn, identical reply for hidden and missing, no absence or salary answers, proposal-based confirmation, invitation and email status reported separately, and no MCP, RAG or agent framework at the start.

## 22. Final approval checklist

- [x] Scope: Phases 0–5, read-only (D1)
- [x] Chat invitations off until Phase 7 *(decided)*
- [x] Masked question text only *(decided)*
- [x] Side panel plus Dashboard prompt box *(decided)*
- [ ] Provider test with made-up questions (D2)
- [ ] Budget (D3) and retention (D4)
- [x] One optional field in the plugin SDK
- [x] One additive migration in Phase 1
- [x] Leave balance correction (D5) and attendance names (D6)
- [ ] May the agent commit to `feat/AI-Agent` during implementation?

**Phases 0–5 were approved and built on 28 December 2026. Release to real users, the AI provider, and Phases 6–8 still need approval.**
