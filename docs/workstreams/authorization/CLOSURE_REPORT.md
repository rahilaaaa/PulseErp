# Authorization workstream closure report

Updated 2026-12-23. **Implementation: complete across Phases 1–6. Manual acceptance: USER-CONFIRMED PASS overall for Phases 1–6. Production readiness: NOT ESTABLISHED.** The user confirmed Phase 6 manual acceptance on 2026-12-23; no per-row observations were provided. Current Phase 5/6 source has not undergone a Codex-run automated suite, browser probe or database verification.

## Delivered work

| Phase | Delivered behavior | Evidence |
|---|---|---|
| 1 | Permission-driven common Overview | `973adf5`, Phase 1 audit |
| 2 | Independent permission-driven feature navigation and route access | `d79a90b`, Phase 2 audit |
| 3 | Scoped HRMS own, team and company access; action-only workflows; frontend navigation and QA personas | `5fa3ae9`, `1a064db`, Phase 3B/3C audits |
| 4 | Billing view/manage via effective permissions; compatibility grants and migrations; Company Details read restriction; protected-role rules; actor-required delegation; legacy-role collision rule; migration/release gate | `ede36dc` (mixed frontend/redesign), `eda2803` (backend and QA), Phase 4 implementation report |
| 5 | Assigned-task Overview widget; explicit resource/action/scope catalog metadata; nested and scoped role-permission matrix; safe editing of visible grants while retaining unavailable/inactive grants | Local uncommitted Phase 5 source and `PHASE5_ACCEPTANCE.md` |
| 6 | Active-account and membership delegation guard; inactive-grant filtering; frontend permission refresh isolation by user/company; QA seed rerun correction; read-only protected-role comparison command; focused unexecuted contention test | Local uncommitted Phase 6 source and `PHASE6_ACCEPTANCE.md` |

## Accepted decisions and architecture

The canonical rules are in `DECISIONS.md`. Backend authorization remains based on the central effective-permission resolver, active company membership, module availability and company-scoped repository/service queries. Controllers continue to call services; HRMS and Project Management remain independent plugins. React navigation and route guards consume effective permissions but do not replace direct API checks. Billing uses `billing.view` and `billing.manage`; no runtime ADMIN-name bypass was restored. A protected role is immutable through ordinary edits and assignment. User-initiated grants require a live actor who effectively holds every **active** permission being delegated; trusted internal operations stay explicit. Company Details full read and update rights remain separate. The redesign history in `ede36dc` remains intact.

Phase 5 added catalog **presentation** metadata without schema changes or new capabilities. The matrix distinguishes own, team, project, assigned, company and legacy scopes. Phase 6 tightened already-approved delegation paths and frontend refresh behavior without adding a new grant, module or endpoint. The policy comparison is a management command for a later approved read-only inspection; it has not been run.

## Security improvements and limits

- Tenant switching and frontend permission state are keyed to both user and company. Permissions clear during refresh; a missed notification can still leave old UI visible until reload, so API authorization remains decisive.
- Billing and Company Details direct reads/writes use their specific permissions. Migration 0007 checks readiness and refuses reserved legacy-slug collisions. The release script orders migrate, verify, start when explicitly used.
- Role assignment and invitation creation/acceptance compare only active grants with the delegator's effective permissions. A missing, inactive or removed actor cannot delegate even an empty active grant set. Existing inactive catalog rows stay ineffective.
- The new contention test covers a grant waiting behind membership suspension or a held-role permission removal. It is **written, not executed**. Other writer paths and deadlock recovery are not proven by this test.
- The Phase 3C QA seed closes only an older open synthetic Ace attendance row before creating today's sample. This correction is **not executed** in this continuation.

## Outstanding verification and approvals

`VERIFICATION_RUNBOOK.md` gives the exact user-run commands and procedures. Outstanding evidence:

1. Current-source backend focused and unified regression, frontend type/build/scenario checks, Django checks and migration-drift check: **NOT TESTED** by Codex. Historical Phase 4 run: 742 tests, zero failures, two ClamAV skips, on earlier source.
2. PostgreSQL delegation contention: **NOT TESTED**. The new focused test must pass on disposable QA settings. Review lock coverage beyond the two tested revocations and any deadlock result.
3. Migration readiness and rollback on disposable QA databases: **NOT TESTED for current source**. Preserve unrelated grants and record pre/post state.
4. Persistent protected-role policy comparison: **BLOCKED pending explicit approval for persistent read access**. The comparison command requires expected DB identity and server-enforced read-only mode. Mismatch remediation needs separate write approval.
5. Persistent migration, permission sync, grant changes, deployment and push: **BLOCKED pending separate approval**. The actual deployment entrypoint is outside the repository evidence; `release.sh` is not wired by a checked-in deployment config. Backup and restoration procedure must be reviewed before a persistent write.
6. Real ClamAV integration: two environment-gated cases remain unverified for current source unless a private clamd is available and the user runs them.

Manual acceptance does not clear these gates. Do not claim production readiness until evidence and approvals are recorded.

## Git state and safe checkpoint plan

At closure review, branch `plan/ui-redesign` was at `eda2803`, matching the last fetched `origin/plan/ui-redesign`. Phase 5/6 changes and this workstream documentation are uncommitted and unpushed. `git status` showed 17 modified tracked paths and the workstream files plus five new code/test paths; no staged paths. No unrelated modification, environment file, credential or temporary artifact appeared in that status list. `git diff --check` returned exit 0 with only Windows LF/CRLF notices. A targeted secret-pattern scan of changed diff and new files returned no matches; this is a targeted scan, not a comprehensive secret audit. No checkpoint was created.

The user subsequently authorized commit and push of the reviewed checkpoint. Verify live status again and stage **only** the paths listed in `CHECKPOINT_PLAN.md`. Review `git diff --cached --name-status`, `git diff --cached --check`, the exact staged diff and a secret scan. If any new unrelated file appears, leave it unstaged. The historical mixed UI redesign commit remains unchanged. The authorized checkpoint precedes the outstanding automated verification and must not be presented as production-ready.
