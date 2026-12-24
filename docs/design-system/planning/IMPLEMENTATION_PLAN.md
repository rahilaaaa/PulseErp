# Pulse ERP UI redesign

**Implementation approved and applied locally.** See the [implementation report](IMPLEMENTATION_REPORT.md) for evidence and open integration checks.
22 December 2026 · Local branch `plan/ui-redesign` · Base `feat/project-management` at `1a064db`

## Approved scope

The user approved the plan from Phase 1 onward. Dark is the default for browsers without a saved preference, with an accessible light switch. Keep React, TypeScript, native controls and plain CSS. Reuse the existing router, feature boundaries, access rules and integration workflows.

The working tree contains **46 page files, 48 page bindings and four redirects**. The largest visual risks are the global CSS cascade, duplicated shell and page spacing, locally styled controls, and moving permission rules. Use a single dark collapsible sidebar, full-width module pages, compact headers, readable typography and semantic color pairs across both modes. Preserve the separate platform and company experiences. Do not copy reference business features.

## Reading order

| Document | Purpose |
|---|---|
| [Progress and recovery](PROGRESS.md) | Start a resumed session here. Check authorization and current work |
| [Current UI audit](CURRENT_UI_AUDIT.md) | Source evidence, architecture, styling, browser sample and limitations |
| [Page and component inventory](PAGE_AND_COMPONENT_INVENTORY.md) | R01–R52, linked source files, conditional views and per-control checks |
| [Gap analysis](GAP_ANALYSIS.md) | G1–G17 with dependencies, complexity, risks and measurable outcomes |
| [Proposed design architecture](PROPOSED_DESIGN_ARCHITECTURE.md) | Token values, ownership, layout, density, accessibility and rollout |
| [Decisions](DECISIONS.md) | Rationale, assumptions and remaining evidence |
| [Risk and approval gates](RISK_AND_APPROVAL_GATES.md) | Invariants, autonomy, exception handling and recovery |
| [Testing and acceptance](TESTING_AND_ACCEPTANCE_PLAN.md) | Commands, initial and refreshed baselines, browser matrix and release tests |

The seven original files beginning at [DESIGN_SYSTEM.md](../DESIGN_SYSTEM.md) remain reference evidence. The proposed architecture documents intentional Pulse adaptations. All work below Phase 0 is a recommendation [R]. Source findings [P] and actual Pulse browser evidence [B-P] are recorded separately from the reference's [V], [I], [R] and browser notes.

## Why this sequence

Start with CSS contracts that can coexist with existing pages. Establish a single shell and reusable controls before moving consumers. Migrate entry paths first, then authenticated core, HRMS, projects and commercial workflows. Keep module purchases with billing so permission, payment, renewal and history states are tested together. Keep both notification scopes together. Delay public theme activation until the last feature is compatible. Fix each slice's regressions before expanding its reach.

## Execution protocol after approval

- Check [Progress](PROGRESS.md) and the current diff. Refresh changed routes, test counts, scope rules and screenshots before the first affected edit. Work from this checkout. The similarly named branch in another worktree is independent.
- For each phase, include the files identified by its inventory IDs and gap rows. Paths below start at frontend/src unless specified. Preserve data owners and make reversible presentation changes in small groups. Record the original state of touched hunks, including unrelated edits. Avoid unrelated cleanup.
- Run the [per-slice checks](TESTING_AND_ACCEPTANCE_PLAN.md) and relevant role and browser cases. Verify both themes during development, including unfinished-route compatibility. A phase closes only after its listed exit conditions and common checks pass and evidence is logged. If blocked, mark partial coverage and continue independent approved work. Never mark an untested gate passed.
- Rollback means removing only the agent's changes for the indicated slice, then rerunning the same checks. No wholesale checkout, automatic commits, pushes or database action. Maintain a working local fallback until consumers pass. Update [Progress](PROGRESS.md) at each boundary. Routine work continues without new prompts. Escalate only under [the approval gates](RISK_AND_APPROVAL_GATES.md).

## Phases

### 0 · Establish the baseline and plan — complete

- **Scope and inputs** — current checkout, project documentation, seven reference files and available safe verification.
- **Work and evidence** — map all paths, controls and screens, analyze gaps and risks, run existing checks and capture public screenshots. Nine documents and four PNGs in this planning directory.
- **Exit** — source register and verification limits recorded. No product changes. Planning acceptance is separate from implementation acceptance. Correct any documentation errors locally while preserving all supplied material.

### 1 · Define themes without changing access or data flow

- **Depends on** overall approval and a refreshed working baseline. G1–G2, G11. Files include frontend/index.html, main.tsx, app/styles/index.css, theme.css and app-level appearance control.
- **Tasks** — record initial authenticated samples where safe. Define semantic pairs, status, charts, shadows and legacy aliases. Bootstrap validated appearance with synchronized native scheme. Stage the switch behind development verification until P9. Keep provider order and identity stable.
- **Risk and exit** — a root change can invert old controls. Test light, dark, blocked storage, reload, OS mismatch, selection, focus and legacy primary pairs. No remount, console regression or unintended public activation.
- **Rollback** — withdraw the bootstrap and new aliases together, restoring the prior global import order.

### 2 · Set typography, spacing and density

- **Depends on** P1. G3–G4, G11. app/styles/*, shared/components/PageHeader.css, licensed font assets if available.
- **Tasks** — establish rem typography and weights, asset fallbacks, spacing, radii, control metrics and one CSS density source. Include accessible focus, state, reduced-motion and forced-color rules. Measure on representative lists.
- **Risk and exit** — guard against clipping, layout shift and weak focus. Verify body, titles, labels, amounts, row targets, zoom, fallbacks and motion with measured styles. No second density writer.
- **Rollback** — restore prior base typography and spacing references while retaining verified color pairs.

### 3 · Unify shell and navigation

- **Depends on** P1–2. G5–G6, G11. app/layouts/*, App.css, route loading surfaces, ProfileDropdown, NotificationBell. Read app/navigation/access.ts and guards as constraints. R11, R46, R51–R52 and every guarded entry.
- **Tasks** — introduce shared sidebar geometry, utility slots, mobile drawer, collapse controls and main content inset. Preserve selected-parent logic, company chooser flow, disclosure state, separate providers and scoped navigation. Reuse native dialog behavior for the drawer.
- **Risk and exit** — compare link sets and direct entry for minimal, own, team, admin, platform and unavailable-module cases. Verify keyboard, focus return, scroll, resize, refresh and company switch. No provider reset or new data request on collapse.
- **Rollback** — restore tenant or platform layout markup and paired width styles as one unit, preserving live authorization edits.

### 4 · Standardize the shared visual controls

- **Depends on** P1–3. G6–G11. shared/components/*, shared CSS, App.css and a small set of representative consumers such as HrmsUi, ProjectsPage and UsersPage.
- **Tasks** — extend PageHeader, PasswordInput, FormDialog and ConfirmDialog. Establish field, button, table, toolbar, pager, tabs, status, alert, empty, loading, popover and tooltip patterns. Use the inventory for per-control migration. Reconcile the shell drawer with the shared focus treatment.
- **Risk and exit** — preserve native semantics, callbacks and error association. Verify a long form, a short confirmation, a populated grid, an empty grid and a filtered list in both modes. Keyboard and pending-state checks pass without clipped controls.
- **Rollback** — restore affected consumer bindings before removing unused shared styles or optional props.

### 5 · Migrate guest, authentication and setup views

- **Depends on** P4. G12. R01–R10, auth/pages, GoogleAuthSection, members/pages/AcceptInvitationPage, companies/layouts and setup pages, auth rules in App.css.
- **Tasks** — unify compact brand, headings, form groups, result states, company status choices and sign-out overlay. Keep query strings, SSO container, conditional fields, setup timing and retry behavior.
- **Risk and exit** — verify normal and invitation flows, challenge and cancel, recovery, unavailable states, workspace auto-selection and setup. Compare against public PNGs and authorized success cases. No provider remount or route drift.
- **Rollback** — restore guest and setup styles and presentation separately from auth providers.

### 6 · Migrate the workspace, administration and both feeds

- **Depends on** P3–5. G13–G14. R12–R15, R17–R19, R21–R23 and R47–R50. dashboard, auth profile, companies, members, authorization, notifications, modules landing, platform-admin and related CSS.
- **Tasks** — align overview metrics and embedded HRMS placement, profile and company editing, member and invitation tables, role matrix, module landing, platform companies, module availability and both feed scopes. Preserve roleEditRules, account state and real-time event boundaries.
- **Risk and exit** — test minimal and restricted states, protected versus system roles, lost membership, company transition, preference grants, paging, platform status confirmations and live/feed fallback. Verify no stale data or cross-scope counts.
- **Rollback** — withdraw one screen family at a time, keeping feed scope and core routing untouched.

### 7 · Migrate HRMS

- **Depends on** P4 and P6 dashboard composition. G15. R36–R45 and embedded R19. features/hrms/Hrms.css, layouts, components and pages.
- **Tasks** — adapt HrmsUi to the shared controls, flatten widgets, unify employee and organization forms, attendance, correction, leave, holiday, allocation and decision states. Preserve linked-row behavior and keyed resets.
- **Risk and exit** — exercise self, team, all, unlinked, action-only and read-only cases. Run existing HRMS tests and verify each dialog, half-day form, balance, approval and embedded heading.
- **Rollback** — revert adapters and dependent HRMS markup together, then verify the dashboard and standalone route.

### 8 · Migrate Project Management

- **Depends on** P4 and stable shell. Scheduled after P7 to reuse validated table and form treatments. G16. R25–R35, features/project-management/pages/* and project-management.css.
- **Tasks** — remove inner page gutter. Migrate overview and personal lists, project creation and detail, lifecycle, board, task detail, policies, submissions, review queue, comments, activity, calendar and reports. Keep local evidence handlers and policy eligibility intact.
- **Risk and exit** — compare scopes, board versus personal deep links, archived states, draft version and scan permutations, review feedback, private download availability and restricted reports. Test local overflow and long filenames. No extra file request or unapproved action.
- **Rollback** — restore list, detail or review presentation with its local styles. Recheck task and project links and file controls.

### 9 · Complete billing, module purchase and activation

- **Depends on** P4, P6 and all migrated surfaces for activation. G17 plus outstanding G1–G11. R16, R20, R24. features/modules/pages/ModulesPage, both billing pages and styles, App.css and app theme controls.
- **Tasks** — align plan, cycle, price, history, catalog, purchase, renewal, cancellation and pricing states. Preserve billingAccess and payment callbacks. Sweep remaining literals and obsolete aliases with a consumer search. Enable the visible theme controls and dark default only after the whole product passes the two-mode smoke matrix.
- **Risk and exit** — verify all four billing modes, platform isolation, safe checkout lifecycle, busy locks, dismissal, currency and renewal. No duplicate request, widened visibility or mixed palette. Test a fresh browser and a returning preference.
- **Rollback** — first restore the prior public appearance default and controls if activation fails. Restore purchase and billing presentation without touching transaction state.

### 10 · Verify the whole product

- **Depends on** P1–9. All R and G entries, existing frontend tests, permitted backend regression environment and browser evidence.
- **Tasks** — run the full [acceptance matrix](TESTING_AND_ACCEPTANCE_PLAN.md). Compare builds, warnings, routes, user journeys, console, requests, keyboard, assistive technology, motion, contrast, zoom and visuals. Fix redesign regressions in the owning slice and repeat dependent cases.
- **Risk and exit** — avoid false confidence from guest-only evidence. Record each route, state, theme and environment. No new failures or unresolved critical coverage. Report remaining noncritical limitations explicitly.
- **Rollback** — isolate the first failing slice, restore that presentation and rerun dependent checks before retrying.

### 11 · Document and report final acceptance

- **Depends on** P10 evidence. Planning records, canonical frontend guidance and any current repository instruction files within approved scope.
- **Tasks** — update verified values, reusable patterns, decisions and limitations. Cross-link the canonical design entry from AGENTS.md and CLAUDE.md if present. If still absent, use one frontend guidance document and reference it when instruction files are established. Never duplicate token tables in instructions.
- **Risk and exit** — reconcile the route register with live source and review the final diff by ownership. Report completed phases, changed files, test results, evidence, outstanding exceptions and approval needs. Keep pending items explicit. No automatic Git publication.
- **Rollback** — correct guidance against tested behavior and reopen any unproven acceptance item.

## Definition of done

Every mapped screen and conditional surface retains the same access, data, actions and workflow. Both modes render coherent accessible controls and full-width layouts. All recorded visual and interaction targets pass, representative integration behavior is verified safely and no critical scope or evidence gap remains. The [progress ledger](PROGRESS.md) distinguishes implementation from release acceptance.
