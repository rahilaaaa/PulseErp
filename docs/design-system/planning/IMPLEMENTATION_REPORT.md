# Pulse UI implementation report

22 December 2026 · Local branch `plan/ui-redesign` · Base `1a064db`

The user approved implementation starting at Phase 1. The visual changes are applied locally across the [52 route declarations](PAGE_AND_COMPONENT_INVENTORY.md). The production build and local browser checks passed. **Release acceptance remains open** for service-backed workflows and manual accessibility checks.

## Delivered changes

| Area | Implementation |
|---|---|
| Appearance | Initial palette in frontend/index.html, theme subscription in app/ThemeSwitch.tsx, paired colors and density in app/styles/theme.css. Dark default with browser-local light override. Local Inter and IBM Plex Mono assets with licenses. See [frontend guide](../FRONTEND_GUIDE.md) |
| Layout | WorkspaceShell, SidebarGroup and the company and platform layouts share a collapsible sidebar, identity row, mobile navigation dialog and skip target. Company and platform notification providers remain separate |
| Shared UI | app/styles/index.css, pages.css, shared/components/controls.css and feature styles use CSS layers. PageHeader, PasswordInput, ModalFrame, FormDialog and ConfirmDialog provide reusable presentation. Existing feature markup also consumes the shared rules |
| Entry and administration | Login, registration, account linking container, onboarding, dashboard, profile, company, roles, members, modules, billing, both feeds and platform administration use common typography, controls and surfaces |
| HRMS and projects | Shared forms, full-width pages, contained table scrolling, project dialogs, progress labels, calendar and board layouts. View switches expose pressed state. Workflow state stays in feature components |
| Subscription | The purchase dialog renders in a portal, makes the application background inert and restores focus on close. Escape uses the existing close action and disabled state. The provider can mount separately from the app. No payment was initiated |

The redesign adds no external package or backend change. Existing work in this tree includes separate changes to authorization, billing, notifications and audits. See [ownership and recovery](PROGRESS.md) before staging or reverting. No commit or remote operation was performed.

## Automated checks

| Check | Outcome |
|---|---|
| `npm.cmd run build` in frontend | TypeScript and Vite passed. 196 modules, 163.93 kB CSS, 683.56 kB minified JS, 180.50 kB gzip JS. The existing 500 kB chunk warning remains. Pre-change JS was 678.35 kB |
| `npm.cmd run lint` in frontend | Exit 0. The same warning counts by rule as the last baseline, 35 set-state-in-effect, 6 exhaustive-deps and 3 only-export-components |
| `node --test tests/*.test.cjs` in frontend | 9/9 passed. Five existing file-level checks and four [appearance tests](../../../frontend/tests/appearance.test.cjs) covering first paint, invalid and blocked storage, contrast of selected pairs, density and CSS variable declarations |
| Django system check and plugin permission sync tests | Zero issues. Four tests passed and Django skipped the database. The mocked plugin failure is expected by a passing error-path test |
| Source inventory and whitespace | 46 page files, 48 page bindings and four redirects. Route paths matched all 52 inventory rows. `git -c core.safecrlf=false diff --check -- frontend` passed |

## Browser results

Headless Chrome loaded the production files in temporary profiles. DevTools fulfilled application and API requests locally with synthetic data. External scripts were suppressed. Guest requests had no session. Protected views used synthetic memberships, enabled modules and broad fixture permissions, including a synthetic platform administrator. Cases include empty lists and populated employee, project and task examples. No real login or customer data was used.

| Cases | Modes and CSS viewports | Result |
|---|---|---|
| R01–R52 | Dark and light at 1440×900 and 390×844, plus light at 320×760 | 260 route loads. Each rendered content with a main landmark. No document overflow or uncaught runtime exceptions observed. Inter passed the browser font availability check. Redirects resolved to the expected overview, HRMS or dashboard destination |
| Login, dashboard, modules, users, employees, project list, board, calendar, project detail, billing and platform companies | Widths 320, 390, 639, 640, 767, 768, 928, 1024, 1280, 1312 and 1920 in dark | No document or main-region overflow. Drawer breakpoint behaved as expected. At 1280 with root text scaled to 200%, forced colors and reduced motion emulated together, no page overflow or running animations observed |
| Dashboard and project list | Desktop | Sidebar 240px expanded and 64px compact. Dashboard heading row 48px. Project title 16px/600, body 14px, search field 44px with 10px radius. Single-line table headers 32/40/48px in compact/default/spacious. Multiline project rows grew to fit |
| Interaction samples | 320, 390, 1280 and 1366 | Theme switch synchronized the attribute, storage and native color scheme. Password reveal worked. Profile, bell, drawer and project modal returned focus on Escape. Employee editor opened. Sign-out confirmation focused Cancel. Subscription dialog fit 320px, made the background inert, then restored it and returned focus on Escape |
| Billing and modules | No billing grants, view only, manage only and both | No grants hid the billing link and produced access denial on direct entry. Subscription GETs occurred only with view access. The paid catalog action was enabled only with management access. No provider handoff was attempted |

The browser checks used a temporary test harness. Only representative screenshots were retained. Browser network errors under interception, including deliberately unavailable sessions and real-time tickets, cannot establish service health. The automated contrast assertions cover defined pairs. They do not establish accessibility conformance for all rendered states.

## Screenshot comparisons

| Surface | Original | Redesigned |
|---|---|---|
| Login | [Guest](baseline/login-1440.png) | [Light](verification/login-light-1440.png) · [Mobile dark](verification/login-dark-390.png) |
| Dashboard | [Original](baseline/dashboard-dark-1366.png) | [Dark](verification/dashboard-dark-1366.png) · [Light](verification/dashboard-light-1440.png) |
| Projects | [Original](baseline/projects-list-dark-1280.png) | [Dark](verification/projects-list-dark-1280.png) · [Light](verification/projects-list-light-1280.png) |
| Employees | [Original](baseline/hrms-employees-dark-390.png) | [Mobile](verification/hrms-employees-dark-390.png) · [Desktop](verification/hrms-employees-light-1440.png) |
| Members | [Original](baseline/users-dark-1280.png) | [Dark](verification/users-dark-1280.png) |
| Platform companies | [Original](baseline/platform-admin-companies-dark-1280.png) | [Dark](verification/platform-admin-companies-dark-1280.png) |

The original authenticated samples include the requested mode in their filenames. The old interface was light only. Additional [captures](verification/) include the [calendar](verification/projects-calendar-light-1280.png), [task detail](verification/projects-tasks-1-dark-1280.png), [billing](verification/billing-dark-1440.png) and [notifications](verification/notifications-light-390.png).

## Remaining acceptance work

- Run the [functional matrix](TESTING_AND_ACCEPTANCE_PLAN.md) with isolated test accounts, including Google sign-in and account linking, workspace switching, restricted roles, HRMS mutations, private project evidence, live notifications and test-mode checkout, cancellation and renewal.
- Run the complete backend suite only with an authorized disposable database and storage. The redesign did not run migrations or modify application configuration.
- Verify Firefox and WebKit, screen-reader announcements, complete keyboard journeys, actual zoom and touch interaction, font fallback, and the remaining high-contrast and loading states. Only Chromium was available for these browser checks.
