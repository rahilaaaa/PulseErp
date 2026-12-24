# Task Workspace · Implementation progress

Branch `ui-organise` · uncommitted working tree · nothing committed or pushed (commit needs explicit approval).

## Baseline recovered 24 Dec 2026 (Claude, resuming the interrupted Codex session)

Measured on resume, before any change in this session:

- `manage.py test pulse_plugin_project_management.tests.test_workspace` (qa_settings, disposable `test_pulse_qa_workspace`) → 5 tests, OK.
- `npx tsc -b` → exit 0. `npm run lint` (oxlint) → 0 errors, warnings only (same rule families as existing pages). `npm run build` → success.
- No AGENTS.md or CLAUDE.md exists in the repository.

Working-tree changes that predate this workstream and are **not** part of it: malware-scanning removal (deleted scanning/malware services, tests, `check_pm_scanner`), migrations `0009`–`0011` (comment attachments, removal of scan state), invitations/settings edits, `test_email.py`, celerybeat files. These are left untouched.

## Phase status

| Phase | Status | Evidence / gap |
|---|---|---|
| 1 Authorization baseline | PARTIALLY IMPLEMENTED | Predicates in `services/workspace.py` match S39 `_can_view_submission` and task visibility. `test_workspace.py` covers reviewer-only, pairing, no-derived-grants. Dedicated access characterization (A1–A6) missing |
| 2 Workspace foundation | PARTIALLY IMPLEMENTED | `GET workspace/`, route adapter, URL tabs, remount on identity. `workspace.css` empty: no `tw-*` class is styled anywhere |
| 3 Overview + atomic edit | PARTIALLY IMPLEMENTED | Locked command, revision HMAC, 409, 204 on visibility loss, pickers. No-op fields still write; edit tests limited to one case |
| 4 Draft work | IMPLEMENTED BUT UNVERIFIED | Dialog uses create-or-get, local merge of mutation responses, serialized writes. A failed upload drops the remaining selected files |
| 5 Versions + detail | IMPLEMENTED BUT UNVERIFIED | Paged SQL-scoped versions, exact pair detail route |
| 6 Reviews | PARTIALLY IMPLEMENTED | Reviews tab, drawer, shared `ReviewDialog`. Queue "View task history" checks a non-existent codename `tasks.view`. Stale decision discards feedback |
| 7 Comments | PARTIALLY IMPLEMENTED | Cursor window. **Bug:** DRF `BooleanField` defaults omitted query params to False, so every unfiltered comment read hides comments with files. List not refreshed after posting. New Comment duplicated in header on Comments tab |
| 8 Activity | PARTIALLY IMPLEMENTED | Three-source keyset merge. Detail drawer shows raw status codes and membership IDs |
| 9 Scale + accessibility | NOT STARTED | No CSS, no budget test, no measurements |
| 10 Regression | NOT STARTED | |

## Rulings

- Ruling: keep the consolidated frontend layout (`Workspace.tsx`, `History.tsx`, `forms.tsx`, `shared.tsx`, `SubmitWorkDialog.tsx`, `client.ts`) instead of splitting into the 18 files listed in 04 — the responsibilities in 04 are all present, the user prefers no unnecessary abstraction — cost if wrong: a mechanical split later.
- Ruling: comments/activity page by replacing one 25-row cursor window (Previous / Load older) instead of retaining three windows — bounded, deterministic, and focus moves to the section heading — cost if wrong: less continuity when scrolling far back.

## Log

(checkpoints appended below)

### Checkpoint 1 · backend (24 Dec 2026)

Fixes, each with a test seen failing first:
- Comment `files` filter: DRF `BooleanField` read an omitted query param as `False`, hiding every comment with files. Controller now validates `request.query_params.dict()`; filter uses `repo.comments_with_files` (`Exists`). Test `TamperingTests.test_comment_file_filter_is_optional` RED→GREEN.
- Atomic edit skips unchanged values under the lock (no `updated_at`, audit or notification for no-ops). `test_unchanged_values_have_no_effect` RED→GREEN.
- Activity drawer projects an allowlist of readable fields (status/decision labels, reviewer names, policy name only with `policies.view`, evidence type only with `attachments.view`). `test_details_use_readable_labels_only`, `test_evidence_details_need_attachment_view` RED→GREEN.

New tests: `test_workspace_access.py` (19, A1–A5/C1), `test_workspace_edit.py` (13 incl. 2 PostgreSQL concurrency races, E1–E4), `test_workspace_activity.py` (4, L1–L3), `test_workspace_budgets.py` (3 + opt-in volume run, P1–P2). All workspace suites: OK.

Modified: `workspace_controllers.py`, `services/workspace.py`, `services/workspace_history.py`, `repositories.py` (`comments_with_files`, `memberships_in_company`).

Volume measurement (`PULSE_PM_WORKSPACE_VOLUME=1`, disposable `test_pulse_qa_workspace`, local Windows PostgreSQL, 20 warm runs each; fixture 1,000 submissions, 1,000 decisions, 10,000 comments, 40,000 audit + 10,000 comment + 10 assignment activity records):

| Read | cold ms | p50 ms | p95 ms | queries | rows | bytes | slowest SQL exec ms |
|---|---|---|---|---|---|---|---|
| Overview | 273.5 | 143.3 | 227.7 | 13 | – | 2,244 | 17.4 |
| Submissions first / page 40 / filtered | 95.2 / 100.4 / 63.6 | 93.9 / 95.2 / 61.6 | 124.8 / 154.3 / 66.4 | 10 | 25 / 25 / 11 | 7,381 / 7,277 / 3,272 | 20.9 / 20.9 / 2.3 |
| Reviews first / page 40 / filtered | 96.3 / 101.2 / 55.9 | 104.7 / 107.1 / 55.0 | 111.2 / 196.1 / 88.8 | 10 | 25 / 25 / 1 | 7,481 / 7,377 / 348 | 18.0 / 18.0 / 0.8 |
| Comments first / cursor at 5,000 / filtered | 64.0 / 90.0 / 71.7 | 54.1 / 53.0 / 63.3 | 61.0 / 90.8 / 110.6 | 11 | 25 | 12,149 / 6,325 / 11,960 | 1.0 / 1.6 / 0.6 |
| Activity first / cursor at 20,000 / filtered / by version | 75.5 / 77.9 / 48.8 / 57.9 | 68.1 / 74.6 / 47.4 / 56.3 | 76.4 / 81.0 / 88.4 / 62.7 | 13 / 13 / 10 / 10 | 25 | ~3,900–4,100 | 0.6 / 5.9 / 0.9 / 19.7 |
| Submission detail | 69.7 | 67.2 | 72.0 | 16 | – | 891 | 0.6 |

Query counts are identical for a 2-row and a 60/120-row history (budget test). Deep pages cost the same as first pages. No index proposal: the slowest plan executes in ~21 ms.

### Checkpoint 2 · frontend (24 Dec 2026)

- `task-workspace/access.ts` (new, pure): tab resolution (overview / permitted / forbidden / unknown), visible tabs, work label, single New Comment entry (Comments toolbar when readable and open, otherwise More). `frontend/tests/task-workspace-access.test.cjs` (new) → 20 assertions pass.
- `client.ts` `useRead`: a refresh of the same URL keeps prior data until the response; failures (403) clear it. Previously every window-focus recheck blanked the page and unmounted the open tab.
- `Workspace.tsx`: readable tab labels, distinct forbidden-section state without a data request, per-action confirmation via live region, generation counter so open history lists refresh after writes, submission page closes the review dialog and reloads after a decision.
- `shared.tsx`: Review dialog keeps unsent feedback on stale errors, allows correction only for feedback validation, treats a missing response as unknown outcome. Evidence grouped by images/videos/documents/links. Version and comment rows restyled with readable states.
- `History.tsx`: filter toggle below 760px with applied count, Clear filters, page "x of y", labelled events, readable activity drawer table.
- `SubmitWorkDialog.tsx`: a failed upload keeps the unsent files for Retry / Skip; Submit blocked while files are queued; Close wording no longer implies the draft is deleted; uncertain writes close and refresh rather than claiming success.
- `forms.tsx`: arrow-key movement in member picker; 204 after edit leaves the workspace; stale reload message.
- `TaskReviewsPage.tsx`: the "Open task" link checked a non-existent `tasks.view` codename; now uses the three task read grants.
- CSS: `workspace.css` written (layout, tabs, menus, entries, filters, container query < 760px). Dialog geometry (standard, wide, right drawer, sticky footer, full-screen < 640px) added to `shared/components/controls.css` because the controls layer overrides features. `pm-evidence-row` styled in `project-management.css`; unused intermediate `pm-workspace-*` / `pm-preview-backdrop` rules removed.

`npx tsc -b` exit 0 · `npm run build` success · `npm run lint` 0 errors (warnings only; `forms.tsx` LocalPreview and TaskReviewsPage effects are pre-existing set-state-in-effect warnings).

- Ruling: no browser automation run in this session — it would need a new seeded QA database plus backend and Vite servers; visual and keyboard checks are listed as manual acceptance below — cost if wrong: CSS defects found later in manual QA.

### Checkpoint 3 · self-review fix (24 Dec 2026)

- Edit command order: reassignment that removes `view_own` ran before the reviewer change, whose service re-checks visibility, so the combined edit returned 404 and rolled back. Reviewer now applies before reassignment, and a reviewer equal to the resulting assignee is rejected explicitly. `test_reviewer_and_reassignment_together_when_visibility_ends` RED (404) → GREEN; `test_reviewer_cannot_be_the_new_assignee` added. Workspace suites: 47 tests OK, 1 skipped (opt-in volume run).
- Ruling: in one combined save, choosing the *current* assignee as reviewer while reassigning to someone else is refused, because the reviewer service validates against the current assignee — the end state would be valid, but allowing it means duplicating the reviewer validation — cost if wrong: that rare change needs two saves.

### Checkpoint 4 · regression (24 Dec 2026)

QA settings, disposable `test_pulse_qa_workspace*` test databases created and destroyed by Django; persistent `pulse` untouched.

- `manage.py check` → no issues. `makemigrations --check --dry-run` → "No changes detected" (warning only that the non-existent base QA database could not be inspected for history consistency).
- Unified `manage.py test . pulse_plugin_project_management.tests` (run before checkpoint 3's fix) → **757 tests, 7 errors, 1 skipped** (skip = opt-in volume run). "FAIL: … billing grant" lines in the log are negative-path fixture output, not runner failures.
- The 7 errors are outside this workstream and reproduce with only `apps.invitations apps.authorization.tests.test_delegation_concurrency` (24 tests, same 7 errors, no plugin code loaded): 6 invitation tests rejected by `lock_actor_authority` ("delegating actor must be an active member"), 1 `test_held_role_permission_removal_commits_before_grant` duplicate `billing.manage` permission. `backend/apps/invitations/integrations.py` carries unrelated uncommitted changes. Not changed here.
- Frontend: `tsc -b` 0, `npm run build` OK, `npm run lint` 0 errors, all 7 `frontend/tests/*.cjs` pass.
- Full Project Management plugin suite after checkpoint 3 → **193 tests OK, 1 skipped** (opt-in volume run), exit 0.

## Final phase status

| Phase | Status |
|---|---|
| 1 Authorization baseline | VERIFIED COMPLETE (automated A1–A5, C1; A6 frontend remount/clear logic implemented, browser check manual) |
| 2 Workspace foundation | IMPLEMENTED, automated checks pass; visual check manual |
| 3 Overview + atomic edit | VERIFIED COMPLETE (E1–E4 incl. PostgreSQL races) |
| 4 Draft work | IMPLEMENTED BUT UNVERIFIED in browser (backend paths covered by existing submission tests) |
| 5 Versions + detail | VERIFIED COMPLETE on API (H1, A3, A5); return-state behaviour manual |
| 6 Reviews | VERIFIED COMPLETE on API (R1–R3 via existing review/concurrency tests + workspace tests); dialog manual |
| 7 Comments | VERIFIED COMPLETE on API (C1, C3 cursor binding); composer manual |
| 8 Activity | VERIFIED COMPLETE (L1–L3) |
| 9 Scale + accessibility | Scale VERIFIED (P1–P2 measured); responsive/a11y (U1–U2) manual |
| 10 Regression | Automated gates run; 7 unrelated core failures open; manual acceptance outstanding |

## Remaining manual acceptance (no browser run in this session)

U1 at 1366×768, 1440×900, 768×1024, 390×844, 320px, both themes, 200% zoom · U2 keyboard-only, focus return, nested preview Escape, dirty close, forced colors · N1 entry from every origin, Back/Forward restores filters and row focus · A6 company switch / grant revoke during slow load and open dialog · D1–D4 in the dialog (resume with unsaved text, middle upload failure → Retry, submit after failed save) · R3 losing client message in the UI · P3 rapid filter/tab changes under throttling.

## Next action for another agent

Nothing is committed. Await the user's approval to commit. If continuing: run the manual acceptance list above against a seeded disposable QA database (runbook §1), and triage the 7 core invitation/delegation failures separately.
