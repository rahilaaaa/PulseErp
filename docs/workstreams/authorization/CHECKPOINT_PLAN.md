# Safe Git checkpoint plan — precommit review

The user approved commit and push after this plan was prepared. This file records the reviewed Phase 5/6 and closure boundary before the checkpoint; verify live Git status and commit ID after it is carried out.

## Intended checkpoint scope

Tracked Phase 5/6 source and focused tests:

```text
backend/apps/authorization/serializers.py
backend/apps/authorization/services/delegation.py
backend/apps/authorization/services/membership_roles.py
backend/apps/authorization/services/roles.py
backend/apps/authorization/tests/test_missing_actor_and_delegation.py
backend/apps/authorization/tests/test_role_permission_services.py
backend/apps/invitations/services/acceptance.py
backend/apps/invitations/services/management.py
frontend/src/app/App.css
frontend/src/features/authorization/PermissionContext.tsx
frontend/src/features/authorization/pages/RolesPage.css
frontend/src/features/authorization/pages/RolesPage.tsx
frontend/src/features/authorization/types.ts
frontend/src/features/dashboard/pages/DashboardPage.tsx
scripts/qa/hrms-phase3c/seed_qa.py
scripts/qa/phase4-core/README.md
```

New Phase 5/6 source and focused tests:

```text
backend/apps/authorization/management/commands/compare_protected_role_policy.py
backend/apps/authorization/presentation.py
backend/apps/authorization/tests/test_delegation_concurrency.py
backend/apps/authorization/tests/test_permission_presentation.py
frontend/src/features/dashboard/pages/AssignedTasksWidget.tsx
```

Workstream record and historical-report reconciliation:

```text
docs/audits/phase4-core-authorization-implementation.md
docs/workstreams/authorization/CHECKPOINT_PLAN.md
docs/workstreams/authorization/CLOSURE_REPORT.md
docs/workstreams/authorization/DECISIONS.md
docs/workstreams/authorization/MASTER_PLAN.md
docs/workstreams/authorization/PHASE4_ACCEPTANCE.md
docs/workstreams/authorization/PHASE5_ACCEPTANCE.md
docs/workstreams/authorization/PHASE6_ACCEPTANCE.md
docs/workstreams/authorization/PROGRESS.md
docs/workstreams/authorization/SESSION_HANDOFF.md
docs/workstreams/authorization/VERIFICATION_RUNBOOK.md
```

There were no unrelated changed paths in the closure status snapshot. Exclude any later unrelated changes, `.env`, private backups/uploads, QA databases, logs, screenshots, `.venv`, build output and personal credential files. Do not use `git add .` or an implicit all-path commit.

## Procedure after explicit commit approval

1. Inspect `git status --short --branch` and `git diff --name-status`. Compare the results with the lists above.
2. Stage the explicit paths above only. Use `git add -- <paths>` in manageable groups or `git add --` with a reviewed path file; do not stage a directory that has acquired new unrelated files.
3. Inspect `git diff --cached --name-status`, `git diff --cached --stat`, `git diff --cached --check` and `git diff --cached`. Confirm the index contains exactly the listed paths and no secret value, environment file or temporary artifact. Check new files with `git diff --cached --` because they were untracked during the initial review.
4. The user authorized this checkpoint before the remaining verification gates. Keep those gates explicitly **NOT TESTED** in the commit and closure record. A later failed gate requires a corrective follow-up and affected retesting.
5. With approval and a reviewed index, commit with a message such as `feat(authorization): complete accepted navigation and security workstream`.
6. Leave the commit local. Pushing `plan/ui-redesign` needs separate explicit approval. Do not rebase, amend or rewrite `ede36dc`.

No stage, commit or push command was executed while the initial plan was prepared. The later user authorization permits the explicit reviewed checkpoint; its resulting commit ID must be verified from Git.
