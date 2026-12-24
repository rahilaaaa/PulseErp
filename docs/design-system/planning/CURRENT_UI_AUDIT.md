# Current Pulse UI audit

[Plan](IMPLEMENTATION_PLAN.md) · [Per-page register](PAGE_AND_COMPONENT_INVENTORY.md) · [Baseline results](TESTING_AND_ACCEPTANCE_PLAN.md)

**22 December 2026.** Branch `plan/ui-redesign`, base `1a064db`. [P] means Pulse source in the working tree. [B-P] means directly observed in this Pulse browser run. [V], [I] and [R] retain the reference meanings of verified source, inference and recommendation. [B-ref] refers only to the supplied ERP browser notes. Risk statements identify things to test.

## Scope and evidence

[P] Reviewed the repository layout, frontend entry, routes and access descriptors, guards, providers, page and component markup, stylesheet rules and assets, test entry points and relevant backend boundaries. The [inventory](PAGE_AND_COMPONENT_INVENTORY.md) records the per-page findings. This is a source audit with limited guest browser coverage. No authenticated visual or full accessibility sign-off.

- No AGENTS.md or CLAUDE.md found in this checkout. Root README.md is empty and frontend/README.md is the Vite template. Use [target architecture](../../layered-architecture/02-target-architecture.md), [frontend migration](../../layered-architecture/07-phase-10-frontend-completion.md), [verification](../../layered-architecture/08-final-architecture-verification.md), [navigation history](../../audits/permission-navigation-phase2.md), [evidence workflow](../../project-management-phase6.md) and [test instructions](../../testing.md) for context. Historical route and test counts do not establish today's baseline.
- [P] The active UI is `frontend/src`. React 19 and TypeScript, BrowserRouter and React Router 7, Google OAuth, Axios, Vite 8, Oxlint and plain imported CSS. No UI kit, theme engine, chart package or bundled font loader in package.json. `frontend/public` contains favicon.svg and icons.svg. The React/Vite starter assets are not a design system.
- [P] Eleven business feature folders. App composes routes and layouts. Features own data and interaction. Shared owns HTTP, company session utilities and four UI components. Dashboard embeds HrmsDashboardPage. HRMS and Project Management also have independent Django plugins. Backend and plugin HTML found in the source scan covers transactional mail. API, email templates, Django internals, SDK, private uploads and backups are outside this React visual change.
- [P] The working tree already had edits in DashboardLayout, SidebarGroup and ProjectDetailsPage. Concurrent authorization, billing, company and notification work appeared during inspection. These documents describe the inspected state, not a freeze of those changes. Recheck the live diff before applying any plan.

## What determines appearance today

[P] `main.tsx` imports App and the global index and theme CSS. App and features also import styles. All selectors share the cascade. `app/styles/index.css` defines one cool light palette, reset, 320px minimum, Inter/Arial stack, 6/10/16px radii and a 32px page gutter. No root mode selector, persistence, native scheme rule or font-face was found. `app/styles/theme.css` aliases platform colors and enumerates feature selectors including controls, surfaces, hover, selection, focus, table and disabled rules. Shared appearance changes therefore depend on specificity and import order.

[P] Initial source scan across 14 CSS files. Counts below are lexical matches for hex literals and rgb/rgba function starts, including fallbacks and repeats. They indicate migration size, not distinct colors or proven defects. Small sizes count explicit 9, 10 or 11px font-size declarations.

| CSS path under frontend/src | Color matches | Small sizes | Finding |
|---|---:|---:|---|
| app/App.css | 348 | 37 | About 4,400 lines covering auth, workspace, profile, users, dashboard, modules, overlays and responsive exceptions |
| app/styles/index.css and theme.css | 17 + 0 | 0 | Single palette and cross-feature override list. Generic anchor hover reduces opacity |
| app/layouts/PlatformAdminLayout.css and SidebarGroup.css | 8 + 0 | 2 | White fixed sidebar versus grouped responsive tenant rules |
| shared/components/PageHeader.css | 0 | 0 | Fluid 23–28px title, breadcrumb at 13px, no 44px row minimum |
| features/authorization/pages/RolesPage.css | 47 | 15 | 9px through 25px, custom matrix, panels and confirmation |
| features/billing/pages/BillingPage.css | 41 | 3 | Separate page padding, heading and local status palette. References to --color-text-muted and --color-border-strong lack corresponding declarations in the scan. Check fallback use |
| features/companies/layouts/OnboardingLayout.css | 23 | 0 | Separate sign-out modal and motion |
| features/hrms/Hrms.css | 21 | 0 | White cards, custom forms, table and status rules, shared dialog styling scoped to HRMS |
| features/notifications/components/Notifications.css | 4 | 2 | 10px badge, anchored 380px panel becomes fixed at 640px, separate list tabs |
| features/platform-admin/pages/BillingPage.css | 8 | 6 | Pricing grid and subscription tables, 860px width constraint |
| features/platform-admin/pages/PlatformAdminPages.css | 213 | 28 | About 2,200 lines, repeated custom modal keyframes, local chips, counts, headings and layouts |
| features/project-management/project-management.css | 13 | 0 | Fractional rem scale, 8px table corners, 24px header margin, page-level padding inside shell |

[P] The four inline style bindings found in TSX set percentage bar widths in platform overview, project overview, project details and reports. Keep data geometry dynamic. The larger color problem is in CSS.

## Navigation and rendering

- [P] StrictMode, BrowserRouter, GoogleOAuthProvider, AuthProvider and PermissionProvider wrap App. Company and platform layouts own separate NotificationProvider instances. The company instance is keyed by active company. NotificationContext handles latest items, unread state, live updates, polling fallback and permission change events. Do not remount it when toggling theme or sidebar.
- [P] `app/navigation/access.ts` supplies main, personal, management and hidden entries. DashboardLayout filters by grants and current module results, checks company identity and listens for company-modules-updated. SidebarGroup auto-expands active descendants. Task details visually associate with the board when present and My Tasks otherwise where available. Hidden HRMS overview remains reachable. Request Leave can be intentionally absent from navigation yet reachable by URL.
- [P] Distinguish navigation filters from permission guards and module checks. ProtectedWorkspaceRoute verifies setup. HRMS keys its outlet by company and permissions. The project guard refreshes availability and redirects when unavailable. Generic module landing checks installation, enablement and access separately. Platform access has its own server check. Preserve each existing decision, including fallbacks, without unifying eligibility logic.
- [P] The preferences route is gated and the bell link conditional while history renders a Preferences link. Treat any discrepancy as a baseline question for the owning feature. During this audit, concurrent edits changed Company Details and Billing from empty permission arrays to explicit guards. The later snapshot requires company.settings.view for details, with company.settings.update controlling editing. Billing accepts billing.view or billing.manage. billingAccess.ts separates history and checkout. roleEditRules.ts separates protected roles from system deletion constraints. Preserve the live rules at implementation time.

## UX and accessibility findings

| Area | Evidence and consequence |
|---|---|
| Shell and hierarchy | [P] Tenant and platform use 250px fixed sidebars with paired left margins and narrower 205px rules. Company has a location-keyed mobile menu at 700px. Platform becomes stacked at 520px. Narrow intermediate widths and long identities need real overflow checks. Company name repeats in workspace info and topbar. The chooser is a separate route. |
| Module scale | [P] PM caps its page at 1440px and adds 28px horizontal padding inside the shell's 32px. Company billing adds another 32px per side. Platform content, management and profile use separate maximums. This consumes working width and misaligns header starts. HRMS already uses a useful flat grid with 16px gaps. |
| Dense work | [P] PM has 680px tables, an 840px calendar and four 230px minimum columns before the 760px board stack. HRMS uses a named keyboard-focusable scroll wrapper. Other table wrappers and toolbars vary. A wide viewport with a sidebar can still have a narrow work area. |
| Interaction | [P] Native FormDialog uses showModal and generated IDs. ConfirmDialog uses fixed IDs and a custom overlay without its own focus containment or Escape handler. More overlays occur in onboarding, roles, platform, modules and projects. Profile and bell already handle outside click and Escape. Tab roles need keyboard verification. |
| Contrast | Calculated from source sRGB pairs. White text on the #dc4444 notification badge is 4.24∶1 at 10px. #80b4f0 on white is 2.16∶1 and #e5eaf2 on white 1.21∶1. These are weak as sole focus or input boundaries. Muted #64748b on #f8fafd is 4.55∶1 before opacity. Verify actual composites and native outlines. Decorative separators need separate treatment. |
| States and motion | [P] HRMS uses alert/status roles and explicit empty or loading branches. Other pages mix spinners, local text, cards and error styles. Some reduced-motion rules exist in App, Roles, Onboarding and platform pages. They do not constitute a global policy. Check loading, sign-out, dropdowns, scan waits and module setup. |
| Dark mode | [P] Hardcoded white panels and fixed colors would survive a root-only switch. Current light styling does not establish dark compatibility. No existing dark-mode screenshot is claimed. |

## Browser sample

[B-P] Chrome rendered the production bundle with intercepted external and API requests. The body computed to 16px and #f8fafd. The login email and password fields have visibly different fills. The registration page scrolls vertically at 390×844. All sampled document widths matched their viewports. The blank area after the SSO divider comes from the isolated run. See [test limits](TESTING_AND_ACCEPTANCE_PLAN.md) before comparison.

[Desktop login](baseline/login-1440.png) · [Mobile registration](baseline/register-390.png) · [Mobile recovery](baseline/forgot-password-390.png) · [Invalid verification](baseline/verify-email-1280.png)
