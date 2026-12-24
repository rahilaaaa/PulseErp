# Redesign progress and recovery

**Local implementation applied. Integration acceptance remains open.** Updated 22 December 2026. See the [plan](IMPLEMENTATION_PLAN.md), [implementation report](IMPLEMENTATION_REPORT.md) and [frontend guide](../FRONTEND_GUIDE.md).

| Item | Recorded state |
|---|---|
| Worktree | D:\Programs\Pulse on local `plan/ui-redesign`, created from `feat/project-management` at `1a064db`. Independent `feat/ui-redesign` worktree untouched |
| Authorization | User approved implementation starting with Phase 1. Local changes only. No commit, push, dependency installation, application configuration change, migration or payment |
| Scope | [R01–R52](PAGE_AND_COMPONENT_INVENTORY.md), [G1–G17](GAP_ANALYSIS.md), [D01–D11](DECISIONS.md). Seven original design reference files preserved |
| Evidence | [Baseline](baseline/), [verification captures](verification/) and [testing matrix](TESTING_AND_ACCEPTANCE_PLAN.md) |
| Next checkpoint | Check real service interactions in an isolated environment, complete manual accessibility and cross-browser coverage, and record any discrepancies before release |

## Phase ledger

The following entries track delivery of code. Acceptance is limited to the checks listed in the report.

| Phase | Status | Scope |
|---|---|---|
| 0 Investigation | Complete | Inventory, planning documents and guest captures |
| 1 Theme | Implemented | Bootstrap, paired roles and tab synchronization |
| 2 Type and density | Implemented | Local fonts, row and control sizing, focus and motion |
| 3 Shell | Implemented | Both layouts, navigation, drawer and company selection |
| 4 Controls | Implemented | Shared rules, headers, dialogs, labels and scroll regions |
| 5 Entry | Implemented | R01–R10, including onboarding |
| 6 Workspace and platform | Implemented | R11–R15, R17–R19, R21–R23, R46–R52 |
| 7 HRMS | Implemented | R36–R45 and embedded dashboard |
| 8 Projects | Implemented | R25–R35 including task, policy and review presentation |
| 9 Commercial | Implemented | R16, R20, R24. Both modes enabled locally |
| 10 Verification | Partial | Local automated, browser and database-free checks complete. Service-backed and manual matrix open |
| 11 Guidance | Delivered | Report and canonical frontend guide written. Release acceptance pending |

## Recovery and ownership

1. Run `git status --short --branch`, `git rev-parse --short HEAD` and `git worktree list`. Check the [gates](RISK_AND_APPROVAL_GATES.md). Keep the local files in this worktree. Untracked files do not travel with a branch.
2. Review changes by hunk. The original tree already had edits in DashboardLayout, SidebarGroup and ProjectDetailsPage. Concurrent authorization work affects the backend, App.tsx, navigation/access.ts, RolesPage, billing, modules, helpers and tests. Preserve it and the existing audits. A full reset to the base would lose unrelated work.
3. Recheck changed routes against the inventory. Run the guide's commands against the actual tree, then resume at the open checks in the report. Preserve existing access decisions and never store credentials, customer data or private attachments with evidence.
4. Roll back only affected presentation hunks together with their style or component dependencies. Use the phase-specific steps in the plan. Recheck the relevant workflow and update the evidence here.

## Session log

- 22 December 2026. Created local branch, inspected seven references and mapped the application. Captured four guest baselines. Refreshed the inventory after concurrent permission changes.
- Following explicit approval, captured five additional synthetic baselines, applied Phases 1–9 locally and ran Phase 10 checks. Fixed focus restoration, active navigation visibility, narrow table and form layout, and accessible labels. Added Phase 11 guidance and recorded remaining checks.
