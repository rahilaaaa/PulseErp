# Authorization progress

Updated 2026-12-23.

| Field | Current value |
|---|---|
| Branch | `plan/ui-redesign`; source HEAD `eda2803`, matching fetched remote before local continuation edits |
| Relevant commits | `973adf5` Phase 1, `d79a90b` Phase 2, `5fa3ae9`/`1a064db` Phase 3, `ede36dc` redesign plus Phase 4 frontend, `eda2803` Phase 4 backend |
| Phase 4 | **USER-CONFIRMED PASS** overall on 2026-12-23; no per-row observations supplied |
| Phase 5 | **USER-CONFIRMED PASS** overall on 2026-12-23; no per-row observations supplied |
| Phase 6 | **USER-CONFIRMED PASS** overall on 2026-12-23; no per-row observations supplied |
| Current task | Closure and remaining verification; all six implementation phases complete |
| Phase 6 implementation | **IMPLEMENTED**. Active-actor delegation guard, inactive-grant filtering, permission-refresh clearing, Phase 3C QA seed correction, read-only protected-role comparison command. |
| Current-source automated testing | **NOT TESTED** by Codex. Focused tests, including PostgreSQL contention, were written but not run. |
| Pending | User-run security/concurrency regression; migration and rollback rehearsal; persistent protected-role comparison with separate approval; actual release-path verification and separate deployment approval. |
| Approval gates | Persistent database access or modification, migrations, grant changes, deployment/push, history rewriting, breaking contracts and new sensitive capabilities remain unapproved. |
| Git at closure snapshot | Phase 5/6 source and workstream docs were local, uncommitted and unpushed at the closure review. The user subsequently authorized commit and push. Exact boundary: `CHECKPOINT_PLAN.md`. Verify live Git status for the resulting commit. Preserve mixed history in `ede36dc`. |

Phase 6 source corrections: `backend/apps/authorization/services/delegation.py` now requires an active account and membership even when the candidate role has no active grants. `membership_roles.py` and invitation create/accept paths check only active grants against the delegator's effective permissions; inactive grants convey no authority. `frontend/src/features/authorization/PermissionContext.tsx` clears old permissions while fetching and checks both user and company identity before exposing them. `scripts/qa/hrms-phase3c/seed_qa.py` closes an older open synthetic Ace record before making today's sample. `compare_protected_role_policy.py` provides a later read-only comparison without executing it now. Added unexecuted regression cases in `test_missing_actor_and_delegation.py`.

Source review found no reason to change the approved billing, HRMS, Project Management, protected-role, migration or release contracts. Existing guards remain backend authoritative. Source review alone does not prove tenant isolation or concurrency under execution. The release script is not referenced by a deployment configuration in this repository; actual external startup remains unverified.

The user confirmed Phase 6 manual acceptance passed overall. `CLOSURE_REPORT.md` records implementation completion and its limits; `VERIFICATION_RUNBOOK.md` gives exact user-run commands. The user later authorized the reviewed Git checkpoint and push; authorization does not clear verification gates. Exact next action after the checkpoint: user runs the remaining QA automated security, contention, migration and rollback gates and records results. Persistent comparison and deployment require separate approvals. Production readiness remains **NOT ESTABLISHED**.
