# Testing and acceptance plan

[Roadmap](IMPLEMENTATION_PLAN.md) · [Route and control matrix](PAGE_AND_COMPONENT_INVENTORY.md) · [Risks](RISK_AND_APPROVAL_GATES.md) · [Progress](PROGRESS.md)

## Implementation results

The [implementation report](IMPLEMENTATION_REPORT.md) records post-change measurements, commands, screenshots and coverage limits. The Phase 0 figures below are the historical comparison point.

## Phase 0 evidence, 22 December 2026

Working tree based on `1a064db`. This is a moving baseline. Concurrent work added billing and role controls and tests between the first and second runs. All results below predate any UI implementation. Node 24.16.0, Vite 8.3.8. Build generated normal ignored frontend outputs. No dependencies installed.

| Check and working directory | Observed result |
|---|---|
| frontend · `npm.cmd run build` | Passed three times, including TypeScript `tsc -b` before Vite. First run 188 modules, 675.64 kB minified JS. Second 190 modules, 677.91 kB. Final refresh 190 modules, 678.35 kB JS. All three builds had 142.67 kB CSS and warned about JS chunks over 500 kB. No build failure |
| frontend · `npm.cmd run lint` | Oxlint exited 0 in all three runs. First 44 warnings, including 35 set-state-in-effect, 6 exhaustive-deps and 3 only-export-components. Second 49, with 35, 8 and 3 respectively plus 3 preserve-manual-memoization. Final refresh returned to 44 warnings with the first distribution. Existing warnings were left alone |
| frontend · `node --test tests/*.test.cjs` | First 3/3 files passed, navigation access descriptors, HRMS scenarios and attendance controls. Second and final 5/5 passed, adding core-authorization-access and role-edit-rules. Counts are test files. No package test script. These tests cannot establish rendered layout or complete workflow coverage |
| backend · `..\.venv\Scripts\python.exe -B manage.py check` | Passed with zero issues reported |
| backend · `..\.venv\Scripts\python.exe -B manage.py test apps.authorization.tests.test_plugin_permission_sync --verbosity 2` | 4/4 passed. Django explicitly skipped the unused default database. The logged mocked registration failure belongs to a passing error-path test. Initial sandbox startup stalled in Daphne's asyncio socket initialization. The authorized retry completed |
| Full backend regression | Deferred. The configured database engine is PostgreSQL. The normal suite sets up a database and migrations. Phase 0 excludes those operations. Historical counts in testing.md are not a new pass |
| Browser | Real headless Chrome, fresh temporary profile, production bundle from the first build fulfilled locally via DevTools request interception. All external scripts suppressed and API calls intercepted with unauthorized responses. No login, token use, checkout, form submission or authenticated data. Initial sandbox browser timed out. The authorized retry rendered the routes below |

### Browser evidence and limitations

| Route | CSS viewport | Observation |
|---|---|---|
| [/login](baseline/login-1440.png) | 1440×900 | Empty email and password form with recovery and registration links |
| [/register](baseline/register-390.png) | 390×844 | Account form. Document height 876px. Screenshot covers viewport only |
| [/forgot-password](baseline/forgot-password-390.png) | 390×844 | Email request and sign-in link |
| [/verify-email](baseline/verify-email-1280.png) | 1280×800 | Invalid or incomplete link state |
| /accept-invitation | 320×700 | Unavailable invitation without token |
| /registration-success and /reset-password | 390×844 | Check-email state and reset form respectively |
| /dashboard, /projects/task-board, /platform-admin/overview | 1280×800, 390×844, 1280×800 | Each ended at /login in the signed-out profile. Only redirect behavior verified |

All ten sampled widths matched document width. Body computed 16px and rgb(248, 250, 253). Chrome Log reported one JavaScript-source error and one network error per sampled navigation under interception. No Runtime exception event observed. Message text was not captured, so cause remains unconfirmed. Repeat with normal test services before classifying errors. SSO widget rendering, success states, authenticated shells and responsive tables were outside this run. Browser transport was stopped after results and captures. No successful end-to-end assertion follows from the guest sample.

## Execution after approval

Before changing appearance, record the then-current branch, working changes and exact commands again. Use an authorized non-production environment with synthetic, already-provisioned company and platform fixtures. Capture representative authenticated screens before editing the relevant slice. If no safe fixture is available, label the gap open, continue independent work and withhold final acceptance. No production mutations, real payments or private attachments. Do not alter access decisions to obtain a screenshot.

1. **Per slice** run the three frontend commands above. Check affected existing assertions and add targeted tests in the established test style for new pure presentation logic where useful. Compare warnings by rule and location. Check source imports, theme aliases, literal colors, unsupported small type, hardcoded gaps, unintended provider changes and route counts. Inspect production CSS as well as dev CSS.
2. **Per route** use the R01–R52 register. Record ID, role, scope, state, mode, density, viewport, browser, result, console/network findings and sanitized evidence path. Compare URL, visible sections, enabled actions, request method/path and field names against the matching baseline. Never store secrets or response bodies. Test redirects and direct links, including refresh, back, disabled module and permission refresh.
3. **Per control** use the control acceptance column. Test pointer, keyboard, focus-visible, hover, pressed, selected, invalid, read-only, disabled, pending and restored states where supported. Exercise loading, no records, no matches, success, server error, denial and safe retry separately. Verify state changes do not remount data owners or reset drafts.
4. **Final backend regression** use [the existing runbook](../../testing.md) only with authorized isolated database setup. From backend the documented suite is `..\.venv\Scripts\python.exe manage.py test . pulse_plugin_project_management.tests --noinput`. Verify disposable database and storage targets first. Do not run against a persistent environment. If setup is outside authorization, report that evidence gap. Do not count the four isolated tests as full parity.
5. **Final comparison** rerun build, lint, all current frontend tests and safe backend checks. Compare route declarations, guard nesting, imports, request contracts and screenshots. Record all deviations, distinguish accepted visual changes from unrelated baseline issues, and correct regressions introduced by the redesign.

### Browser matrix

- Capture all non-redirect routes in light and dark at desktop and narrow widths. Test all redirects. Use 390×844 and 1440×900 as defaults. Add 320px, 639/640, 767/768, 1024, 1280 and wide desktop for shell, forms, tables, calendar, board, details and overlays. Exercise content widths around 640 and 1024 independently of viewport. Include long names, high counts, empty and populated tables, long validation text and file names.
- Use available Chromium plus Firefox and WebKit where available. Record unavailable engines and remaining risk explicitly. Validate 200% text resizing, 400% browser zoom or equivalent 320px reflow, touch, reduced motion, forced colors, keyboard-only and a screen-reader smoke pass on one route of each pattern. Test tab and shift-tab order, Escape, Enter, Space, arrows, focus return, skip navigation, landmarks, headings, labels, live announcements and modal isolation.
- Toggle light on a dark OS and vice versa. Test empty, invalid and unavailable storage, reload, first paint, open popup, company changes and sign-out. Verify native controls, scrollbars, statuses, focus and popovers. Measure effective background and text pairs, including hover and focus composites. Check normal text ≥4.5∶1, large text and essential control indicators ≥3∶1. Ensure current, error and status information has a non-color cue.
- Measure page title 16px/600, header row ≥44px with 16px separation, 14px body, 12px label floor, 10px card/control radius, 44px default controls and a normal single-line 40px comfortable row at default root size. Verify 32px compact and 48px spacious targets on representative grids. Header and rows grow on wrap. Verify no page-level sideways scroll, clipped controls, overlapping header or double content gutter.

### Functional regression matrix

| Surface | Required comparison |
|---|---|
| Auth and setup R01–R10 | Normal and invited login or registration, suspended membership, Google success, challenge and cancel, missing and expired links, validation, recovery, zero/one/many memberships, disabled options, company creation, workspace completion and retry. No redirect loop or duplicate submit |
| Shell and routes | Guest, member with minimal grants, personal-only, manager, admin and platform contexts. Compare main and grouped entries, hidden overview, request-only leave, task-detail parent, board composite rule, generic module, absent or disabled module, lost permission, stale request, module update and company change. No previous-tenant rows, focusable hidden links or leaked counts |
| Workspace and platform | Empty and populated dashboard with and without embedded HRMS. Profile edit/cancel, company.settings.view and update independently, users and invitations, protected role editing, non-protected system role and deletion limits. Platform access retry/denial, companies paging, status confirmation, installations and global availability |
| Notifications | Company and platform feeds stay separate. Test bell, read toggles, mark-all, cursor, filter, event preferences, permission change, reconnect and polling fallback. No duplicated events or lost unread counts |
| HRMS R36–R45 | Own, team, all, unlinked and restricted scopes. Directory and organization controls, employee editor, attendance action-only versus history and corrections, manager and half-day constraints, balances, annual allocation, cancellation, holidays, approval and rejection. Open a linked record and switch company |
| PM R25–R35 | Own versus broader scopes, lifecycle, members, task creation and changes, reviewer and policy inheritance, draft versions, evidence removal, pending/clean/infected/failed states using synthetic data, failed rescan eligibility, protected download and submit conditions, review outcomes, comments and activity. Exercise all report tabs including restricted workload, board, calendar dates and pages |
| Billing R16, R20, R24 | None, view-only, manage-only and full. No history fetch without view. Checkout requires management. Test catalog free/paid flows, provider success, cancel, failure, pending verification and renewal in test mode. Verify no double charge, cancellation lock, amount and currency, platform pricing validation and separate platform scope |

## Release standard

Every route, layout, reusable control and critical state has a recorded result. All authorized checks pass without new warnings, unexpected runtime errors or behavior regressions. Verify both modes, responsive constraints, keyboard and contrast targets, private data boundaries and correct requests. Any missing critical evidence remains explicitly open. A completed plan or compilation alone cannot close an implementation phase that needs rendered evidence.
