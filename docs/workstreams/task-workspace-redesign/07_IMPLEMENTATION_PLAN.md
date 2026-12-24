# Ten implementation phases

[R] Build on the current intermediate workspace. Each row is an independently reviewable increment. F and P identify the feature and plugin roots in [01](01_CURRENT_STATE_AUDIT.md). W = F/task-workspace/. Use [02](02_PERMISSION_AND_ACCESS_MATRIX.md) as the gate for every slice, [05](05_API_AND_DATA_REQUIREMENTS.md) for endpoint contracts, and [08](08_TESTING_AND_ACCEPTANCE.md) for acceptance IDs.

[A] presentation · [B] frontend structure · [C] required backend support. [D] additions are excluded and listed in [09](09_DECISIONS_AND_RISKS.md). No schema change in phases 1–10. Phase 9 may produce a separate index proposal. Use disposable fixtures throughout.

## Delivery sequence

| Phase and objective | Create | Modify and reuse | Dependencies and implementation order |
|---|---|---|---|
| 1 · Establish authorization parity [B/C] | P/tests/test_workspace_access.py, frontend/tests/task-workspace-access.test.cjs | Reuse tests/support.py, test_tasks_api.py, test_reviews.py, test_submissions.py, navigation-access.test.cjs | Characterize existing endpoints, capture list versus detail and action versus read differences, record permitted fields and denials before changing callers |
| 2 · Stabilize workspace [A/B/C] | P/services/workspace.py, P/workspace_serializers.py, W/Workspace.tsx, WorkspaceHeader.tsx and useWorkspace.ts | P/urls.py, controllers.py, repositories.py, F/api.ts, types.ts, pages/TaskDetailsPage.tsx, src/app/App.tsx. Reuse task scope, PermissionContext, PageHeader | After 1, implement summary and actions, bind identity-aware reads, normalize URL state, move existing tabs into shell, verify each origin |
| 3 · Overview and atomic edit [A/B/C] | W/Overview.tsx, EditTaskDialog.tsx, MemberPicker.tsx, PolicyDialog.tsx, P/tests/test_workspace_edit.py | Extend workspace contracts and repositories. Extract shared helpers in services/tasks.py and reviews.py. Reuse locking.py, policies.py, FormDialog and ConfirmDialog | After 2, bind limited previews, validate candidate scope, implement locked command, then replace three saves. Preserve separate policy, start, cancel and reopen operations |
| 4 · Draft work [A/B/C] | W/SubmitWorkDialog.tsx and Requirements.tsx | F/api.ts, TaskDetailsPage, components/EvidenceActions.tsx, workspace serializer. Reuse submissions.py, evidence.py and private loaders | After 2–3, expose allowed draft operation hints and limits, resume existing draft, derive checklist, serialize writes, keep user input on failure |
| 5 · Versions and detail [A/B/C] | W/Submissions.tsx, HistoryToolbar.tsx, useHistoryPage.ts, F/pages/SubmissionDetailsPage.tsx, P/services/workspace_history.py | Extend P routes, controllers, serializers and repository queries, F/api.ts, types.ts and App.tsx. Reuse ProjectPagination and file controls | After 2 and 4, scope version rows in SQL, paginate and add exact-pair detail. Bind URL filters and restore origin |
| 6 · Decisions [A/B/C] | W/Reviews.tsx, DetailDrawer.tsx, ReviewDialog.tsx | F/pages/TaskReviewsPage.tsx, SubmissionDetailsPage, workspace history reads. Reuse services/reviews.py, decision serializer and ModalFrame | After 5, expose actual decision rows, load full decision, share decision UI with queue, reconcile concurrent responses |
| 7 · Discussion [A/B/C] | W/Comments.tsx and CommentDialog.tsx | Extend history reads, hooks, F/api.ts and preview controls. Reuse collaboration.py and comment file API | After 5, add cursor reads and stable anchor, gate composer independently, preserve supported uploads |
| 8 · Activity [A/B/C] | W/Activity.tsx, P/tests/test_workspace_activity.py | Extend history service and repositories, reuse DetailDrawer and toolbar | After 5–7, implement scoped three-source merge, per-event projections and permitted detail links. Preserve audit records |
| 9 · Scale and accessibility [A/B/C] | P/tests/test_workspace_budgets.py, disposable load fixture helper | W/workspace.css introduced with shell, F/project-management.css, affected read queries and controls. Reuse test_query_budgets_tasks.py patterns | After 2–8, run volume matrix, fix measured issues, verify themes, reduced motion, contrast and small layouts. Isolate any index proposal |
| 10 · Regression and rollout [A/B/C] | Acceptance evidence for the reviewed revision | Existing plugin suite, frontend tests, route registration and release notes as needed | After all gates, compare legacy callers and workspace outcomes, record acceptance, promote only a reviewed release with a known working rollback build |

## Completion and rollback by phase

Each phase requires both checks in its row, a denied-access case, no unauthorized payload and a request-count check. Keep each increment reversible. Use the prior reviewed build for rollback, preserving committed business data.

| Phase | Automated evidence | Manual exit criterion | Primary risk and rollback |
|---|---|---|---|
| 1 | A1–A6 characterize current responses | Compare same-role users on different projects | Incorrect baseline. Resolve against services before wiring UI |
| 2 | N1, A1–A6, P1 | Refresh every allowed URL, switch company during load | Stale context. Restore prior route adapter |
| 3 | E1–E4 including transactional failure | Save dates and people together, trigger stale edit, cancel safely | Partial writes. Restore old dedicated controls and disable new command together |
| 4 | D1–D4 | Close and resume draft with saved files and unsaved text | Lost work. Restore prior draft UI using existing draft IDs |
| 5 | H1, A3, A5 | Open deep version, preview and return to same filters | Broken history links. Restore existing list and route fallback |
| 6 | R1–R3 | Review through queue and workspace with different grants | Duplicate decision. Revert workspace decision entry, retain queue |
| 7 | C1–C3 | Load older comments then post a file-only comment | Leaked history. Restore prior comment surface with read gate intact |
| 8 | L1–L3 | Inspect equal-time events and missing metadata | Disclosure or misleading history. Disable new drawer and timeline projection |
| 9 | P1–P3, U1–U2 | Laptop, tablet, phone, both themes and keyboard | Performance or style regression. Revert affected query or scoped CSS increment |
| 10 | G1, all earlier checks | Verify representative user journeys and fallback build | Regression across callers. Redeploy prior verified UI/API pair and reconcile in-flight work |

Do not postpone authorization, paging or responsive layout until hardening. Introduce workspace.css in phase 2 and extend it with each surface. Each new API slice includes its controller, URL, response serializer, service, repository function, client types and focused tests even when the table lists only the primary files.
