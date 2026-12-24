# Authorization workstream master plan

Updated 2026-12-23. Source of truth for continuation: this directory, with the detailed phase reports in `docs/audits/`. Repository state verified on `plan/ui-redesign` at `eda2803`; fetched `origin/plan/ui-redesign` is identical and the working tree was clean before these documents were added. Historical reports describe earlier states and must be read with their dates.

## Objective and architecture

Provide permission-driven navigation and granular, tenant-safe backend authorization across Pulse without replacing the controller/service/repository split, modular plugins, central effective-permission resolver, React structure, or approved design system. Backend checks remain authoritative. Trusted internal grants are explicit.

## Verified implementation

| Phase | State | Evidence and remaining gate |
|---|---|---|
| 1: common Overview | Implemented, previously accepted | `973adf5`, `docs/audits/permission-overview-phase1.md` |
| 2: independent feature navigation | Implemented, previously accepted | `d79a90b`, `docs/audits/permission-navigation-phase2.md` |
| 3: HRMS scoped authorization | Implemented, previously user-confirmed | `5fa3ae9`, `1a064db`, Phase 3B/3C reports and QA runbook. Earlier acceptance belongs to that source version. |
| 4: core consistency | **USER-CONFIRMED PASS** (overall manual acceptance, 2026-12-23; no per-row evidence supplied) | Backend and QA work is in `eda2803`; frontend Phase 4 work is mixed into redesign commit `ede36dc`. Historical 742-test result was not repeated. Persistent comparison remains a separate gate. |
| 5: dashboard and permission matrix | **USER-CONFIRMED PASS** (overall manual acceptance, 2026-12-23; no per-row evidence supplied) | Existing Overview and Roles matrix extended with assigned tasks, catalog metadata, distinct scopes, and grant-preserving edits. |
| 6: final security/integration | **USER-CONFIRMED PASS** (overall manual acceptance, 2026-12-23; no per-row evidence supplied) | Corrected inactive-grant delegation and inactive actors, cleared frontend permissions during refresh, repaired across-date QA seed reruns. Automated and persistent gates remain open. |

Phase 4 source review found effective-permission billing guards; billing catalog, seed and migrations 0006/0007; Company Details read protection; protected-role edit limits; actor-required delegation in role edits, membership assignments and invitations; reserved legacy billing slug; and a migration plus release-script gate. These paths are in the two commits above. No missing Phase 4 source file or local-only change was found.

## Dependencies and acceptance

1. Phase 4 manual browser acceptance was confirmed by the user overall on 2026-12-23. No per-row evidence was supplied. This cleared the Phase 5 implementation dependency.
2. The persistent protected-role comparison is an independent **BLOCKED** approval gate. It requires explicit permission for persistent database access, even if read-only. Do not conflate a synthetic QA result with this comparison. No persistent migration, sync, grant change, or deployment is authorized.
3. Phase 4 concurrency: the source takes actor membership and role row locks, and historical sequential revocation tests exist. A threaded race was not demonstrated. Record this as an evidence gap, not a pass; include it in Phase 6 security review. A proven privilege escalation is a critical blocker.
4. The Phase 3C seed's across-date open-attendance conflict was corrected in Phase 6 source. It remains **NOT TESTED** until run on disposable QA data.
5. Phase 5 and Phase 6 were user-confirmed passed overall on 2026-12-23. All six implementation phases are complete. Automated, persistent and deployment verification remain separate gates. No automated tests are to be executed by Codex without an explicit request.

## Phase 6 implementation and review

Source inspection covered the central resolver, membership and invitation services, PM and HRMS scope/module guards, billing controllers, Company Details, role protection, permission refresh, migrations 0006/0007 and the release script. Corrections within the approved contract: require an active delegating account and membership even for an empty grant set; ignore inactive grants when checking what a role assignment or invitation delegates; clear frontend permissions during a refresh and whenever the active user or company differs; close only a prior-day open synthetic Ace attendance row before reseeding Phase 3C QA data. A separate read-only protected-role policy comparison command was added for later approved use. Focused tests were added for inactive-grant delegation and inactive inviter refusal, but none were executed. No schema or permission capability was added. The full manual and remaining evidence list is `PHASE6_ACCEPTANCE.md`.

## Security risks and approval gates

- Role grant races outside paths that take the documented locks may leave a concurrency gap. The existing report does not prove coverage of every status or role deletion path.
- `company-admin` provisioning rewrites policy grants; `sync_system_role_permissions` can remove stale grants. Neither is a casual deployment step.
- Migration 0007 refuses a reserved-slug collision; its gate requires a protected company-admin with billing grants in each company and the transition role for legacy ADMIN memberships. Existing ADMIN memberships created after deployment need explicit billing assignment.
- Frontend permission state can lag revocation; direct API checks must continue to deny unauthorized requests.
- A permission-change notification can be missed. The UI now clears stale grants when refresh starts, but a missed event still needs reload; backend APIs must deny regardless.
- Source review does not establish the threaded lock behavior, persistent role state, the real service startup entrypoint, or rollback safety on a deployed database. These remain explicit verification gates.
- Persistent access/modification, persistent migration or grant changes, destructive database work, breaking authorization contracts, new sensitive grants, major architecture, irreversible actions, Git history rewriting, push and external deployment require explicit approval. The persistent comparison was previously stopped by automatic approval review; do not assume authorization from the old report.

## Exit criteria

Phase 4: user-confirmed manual pass overall; historical 742-test result remains historical evidence only. Phase 5: Overview and matrix behavior match explicit permission metadata, scope distinctions, grant editing and protected-role rules, then receive manual acceptance. Phase 6: source-level security findings are resolved, deployment/migration plan is reviewed, manual integration checklist is user-confirmed, and separate persistent/deployment approval gates are cleared before any production-readiness claim.
