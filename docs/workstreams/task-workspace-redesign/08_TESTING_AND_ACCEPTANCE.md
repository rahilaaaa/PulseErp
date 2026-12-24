# Testing and acceptance

[R] Future verification plan. No tests, builds, API calls against Pulse, or database operations were run for this planning pass. Use synthetic users and disposable PostgreSQL only. Follow the repository QA guard in [the verification runbook](../authorization/VERIFICATION_RUNBOOK.md). Record revision, environment, role grants, object relationships, action, expected and actual result, query count, skips and evidence. Use a second tenant and unrelated projects within one tenant.

## Authorization and navigation

| ID | Fixture and action | Pass condition |
|---|---|---|
| A1 | Read-only via each task read grant separately. Try own, managed, member and unrelated tasks | Only permitted tasks resolve. No hidden section requests or writes. Project management alone does not grant task visibility |
| A2 | Visible task with update only, assign only, reassign only, then combine with Manage and member/project reads independently | Update lacks management scope until granted. Assign can change reviewer with prerequisites but cannot reassign. Reassign may enable both. Missing directory rights reveal no candidate list |
| A3 | Create-only subject, delegated submitter, list-only reader, review-only assigned and unassigned users | Writer opens permitted draft without listing. Own reads follow subject. Reviewer without list rights can use qualifying detail and queue. Direct unauthorized list denied |
| A4 | Same role, different assignments or membership. Custom company roles with combinations of comments, activity, file and review rights | Tabs, buttons, counts and fields follow object scope. Permissions resolve independently. No role-name comparison |
| A5 | No access, inactive membership, disabled module, another company, wrong task/version pair, guessed attachment/event, tampered filters and cursors | Direct UI and API calls denied consistently with existing 403/404 conventions. No names, metadata, totals, selectable values, side effects or object-existence leaks |
| A6 | Remove project member, revoke grant, change company or log out during a slow request, preview or open dialog | Recheck remaining grants. Discard stale reads, close invalid views, clear private URLs and block stale writes. Company-wide access still works when independently granted |
| N1 | Enter from My Tasks, Board, project and My Projects, overview, reports, review queue, Calendar and notification. Refresh, Back, Forward, invalid tab and direct detail | Existing links work. Return restores filters, sort, page, focus and scroll. Queue-only reviewer retains access. Forbidden tabs issue no history GET |

## Writes and histories

| ID | Exercise | Pass condition |
|---|---|---|
| E1 | Change title, dates, priority and assignee together. Send an invalid reviewer or unauthorized field with a valid edit | One atomic success or complete failure. No partial data, assignment, audit or notification. Invalid date pairs and forbidden status writes fail |
| E2 | Two simultaneous editors, draft created during assignment, project closed during edit | Stale revision or ineligible change rejected. Existing draft blocks assignee change. Dirty inputs survive a recoverable conflict |
| E3 | Reassign reviewer while a review is pending. Try inactive, non-project and self candidates. Save unchanged data | Pending version follows valid reviewer. Old reviewer loses decision power. No new effects for no-op. Notifications follow successful commit only |
| E4 | Start, cancel, reopen, override policy, and change policy after draft | Start only by eligible assignee in active project. No cancel while in review, completed or already cancelled. Reopen cancelled to To Do only in active project. Policy snapshot protected after draft |
| D1 | Open twice and race two draft requests. Save an incomplete description, close, refresh and resume | One active draft, correct version and persisted text. Dirty dismissal is explicit |
| D2 | Required, optional and alternative groups, duplicate evidence types, whitespace, minimum length, unsupported content, count, per-type and aggregate limits, bad HTTPS credentials | Checklist follows snapshot and backend validates independently. Duplicate type counts once. Hidden evidence status remains indeterminate |
| D3 | Upload multiple files with a middle failure, retry only failed file, remove, preview, add/delete link, storage error, denied download | Successful files persist once. Input survives. Removing files/links needs no list read. Blob URLs released, no private path exposed. File deletion follows commit |
| D4 | Submit with unsaved text, failed PATCH, duplicate clicks, timeout, on-behalf submission and review-free policy | Save precedes submit. Failed save stops submit. Reconcile unknown response before retry. One submitted version, correct notifications. No-review completes task |
| H1 | Filter, sort and page through versions, open details and historical links, try editing submitted work | Matching records only, no duplicated draft, stable return state, immutable historical versions, attachment metadata independently gated |
| R1 | Assigned eligible reviewer approves, then separately requests changes with empty and valid feedback | Approval completes. Changes require trimmed feedback and return task to in progress. Resubmit creates next version. History preserves each earlier decision |
| R2 | Try self-review as subject and on-behalf submitter, removed reviewer, stale version, old version, decided submission, closed project | Denied with no extra review, status change, audit or notification |
| R3 | Concurrent conflicting decisions from queue and workspace on separate database connections | Exactly one decision and transition. Losing client refreshes current state without retrying |
| C1 | Comment view only, create only, combined and neither | Viewer sees authorized history and files. Writer may post without listing. No inferred read or unsupported edit, delete, reply or moderation action |
| C2 | Empty, text-only, file-only, 2,000 and 2,001 characters, five and six files, partial storage failure | Existing boundaries enforced. Failed post leaves no partial comment or stored orphan from failed writes. Input retained for correction |
| C3 | Filter, load older, insert newer, return from preview and switch task | No jumps, duplicate IDs or previous-task results. Correct author and attachment visibility |
| L1 | Audit, assignment and comment events at identical times, paged forward and backward | Stable order including source and ID, no gaps or duplicates |
| L2 | Missing actor, removed evidence, absent before-state, policy override, unknown event | Readable neutral labels. No invented creation, priority change, reason or filename |
| L3 | Activity-only user searches restricted submission, comment and file details and opens related drawers directly | No restricted data in labels, filter choices, counts, responses or links |

## Scale and release gates

- **P1** Capture Overview traffic with small and full fixtures. No unbounded histories, hidden calls, member lists or file bodies. At most three comment previews and one latest authorized item of each requested kind.
- **P2** Apply the [volume matrix](06_PERFORMANCE_AND_SCALABILITY.md). Compare first, deep and sparse pages. Fail on per-row queries, duplicate joins, growing response size at fixed page and field bounds, or rendering the full history.
- **P3** Rapid search, sort and tab changes under throttling. Verify cancellation, last-request ownership, stable cursor navigation, targeted invalidation and retry after explicit errors.
- **U1** Check 1366 × 768, 1440 × 900, 768 × 1024, 390 × 844 and 320px wide, both themes and 200% zoom. Inspect long names, title and description, empty values, missing reviewer, skeletons, offline retry, touch targets and keyboard-visible footer.
- **U2** Keyboard-only navigation, accessible names, status text beyond color, contrast, focus trap and return, picker Escape, nested preview dismissal, dirty close, validation announcement, forced colors and reduced motion.
- **G1** Run Django checks, migration drift check, focused workspace suites and existing plugin tests including task APIs, lifecycle, policies, review, concurrency, query budgets, reminders and monitoring. Run the [unified regression](../../testing.md) once in QA, frontend build, lint and navigation-access scenarios. Verify old endpoint contracts and existing links. Record failures and skipped cases separately. Rehearse prior-build rollback with a draft, submitted version, pending review and comments. No release until access and workflow failures are resolved.
