# Phase 4 Core Authorization Implementation

> **Current-state reconciliation (2026-12-23):** This report preserves the implementation-time snapshot below. The Phase 4 backend, migrations, QA tooling, deployment script and audit files were subsequently committed as `eda2803`, which is the tip of `plan/ui-redesign` and matches fetched `origin/plan/ui-redesign`. The Phase 4 frontend remains in the mixed redesign commit `ede36dc`. The working tree was clean before the continuation documentation was added. The user subsequently confirmed **Phase 4 manual acceptance passed** (overall; no per-row observations supplied), recorded as **USER-CONFIRMED PASS**. The reported 742-test run is historical and was not repeated. The QA server and database availability stated below was not rechecked. For current status, see `docs/workstreams/authorization/PROGRESS.md`.

Written for: engineers reviewing and deploying Phase 4, and the person doing manual browser acceptance.

Status:

- Automated implementation and verification: complete, including the privilege-escalation remediation and the delegation contract approved in final security acceptance (sections 0 and 5).
- QA environment: ready for manual acceptance on the disposable database `pulse_qa_phase4_core`, with the backend (port 8100) and frontend (port 5180) running locally (section 8).
- **Manual browser acceptance: NOT RUN. Not claimed.** The checklist in section 7 must be executed and recorded by a person.
- Git: nothing committed or pushed by this work. Commit `ede36dc` already contains part of the Phase 4 frontend (section 2). Commit decisions are the user's.
- Persistent database: not accessed or modified during implementation, testing or QA. The persistent protected-role comparison remains a separate, read-only approval gate (section 9).

Decisions implemented: D1–D7 from [phase4-billing-company-authorization-plan.md](phase4-billing-company-authorization-plan.md), as approved, plus the delegation rule and legacy-role provenance rule in section 0.

---

## 0. Approved decisions (final security acceptance)

| Topic | Decision | Implemented in |
|---|---|---|
| Git history | Keep `ede36dc` and its history. Do not split, reset, rebase or amend. Document what it contains. | Section 2 |
| Delegation | An actor may grant only permissions it effectively holds, in addition to the delegation or management permission it already needs. The owner bypass, protected-role rules, self-assignment rule and tenant isolation are unchanged. Removals and demotions stay unrestricted. | Section 5 |
| Missing actor | Every user-initiated grant fails closed when the actor is missing. There is no bypass flag and no implicit trusted mode. Trusted internal operations are separate, explicitly named functions. | Section 5.4 |
| Legacy billing role | The role is migration-owned only if the migration created it. An exact description match is not proof of ownership. A user cannot create or rename a role to the reserved slug, and the migration refuses to run if the slug is already taken in a company. | Section 3 |
| Deployment gate | Migration-level gate accepted: migration 0007 ends with a verification step that aborts the migration. A release script enforces migrate, then verify, then start. No persistent protected-role provisioning. | Section 6 |
| Concurrency test | The `reset_sequences` correction is accepted (section 4). | Section 4 |
| Browser acceptance | Not run. The checklist is extended with delegation scenarios (section 7). Not to be reported as passed. | Section 7 |

---

## 1. Implemented changes mapped to D1–D7

| Decision | Implemented change | Where |
|---|---|---|
| **D1** Billing authorization model | Billing API guards use effective permissions through the central resolver `get_company_permissions`, which keeps the owner bypass. `billing.view` gates reads; `billing.manage` gates mutations. `require_billing_admin` and its role-name check are removed. No runtime role-name fallback. | `backend/apps/billing/permissions.py`, `backend/apps/billing/controllers/subscriptions.py`, `backend/apps/billing/controllers/payments.py` |
| **D2** Billing grants and rows | `billing.view` and `billing.manage` are core permissions in the catalog, the core seed command and the protected company-admin policy. Migration 0006 registers them and grants both to every protected `company-admin` role additively. | `backend/apps/authorization/catalog.py`, `.../management/commands/seed_core_permissions.py`, `.../services/provisioning.py`, `.../migrations/0006_billing_permissions.py` |
| **D3** Company Details read scope | Full profile (`GET /api/companies/profile/`) requires `company.settings.view`. Minimal identity (`active_company`: `id`, `name`, `role`) from the membership selection endpoint stays available to every active member. Profile updates return the full profile only to callers with `company.settings.view`; other callers get `{id, name}`. No automatic grant of `company.settings.view` to existing roles. | `backend/apps/companies/permissions.py` (`CanViewCompanyProfile`), `backend/apps/companies/controllers/profile.py` |
| **D4** Canonical company update codename | Company settings updates use `company.settings.update`, as do company-status notifications. No `company.update` references remain in the changed scope. | `backend/apps/notifications/core_events.py`, `backend/apps/notifications/events.py`, `backend/apps/authorization/catalog.py` (NAV entry) |
| **D5** Protected-role grant set | The five tracked grants are preserved; the two billing grants are added. No other codenames are created. | `backend/apps/authorization/services/provisioning.py`, `.../migrations/0006_billing_permissions.py` |
| **D6** Role editing restrictions | `is_protected` is the edit gate in backend and frontend. Protected roles cannot be renamed, have permissions edited, be deleted, or change membership. Non-protected system roles can be renamed and have permissions edited by holders of the role-management permissions. Deletion stays blocked for every system role. | Backend: `backend/apps/authorization/services/roles.py`. Frontend: `frontend/src/features/authorization/roleEditRules.ts`, `frontend/src/features/authorization/pages/RolesPage.tsx` |
| **D7** `OWNER_FLOOR` | Removed. Verified unused. `COMPANY_PERMISSIONS` and `NAV_CATALOG` were left as they were (out of scope). | `backend/apps/authorization/catalog.py` |

### Additional items in scope

- **Legacy ADMIN transition** (plan D2, refined as approved): migration 0007 gives billing to existing ADMIN memberships only, through a dedicated custom role `legacy-billing-administrators` in each affected company, assigned only to those ADMIN memberships. Shared roles are not granted billing. See section 3.
- **Notification delivery eligibility**: email delivery for `company.status_changed`, `billing.payment` and `billing.problem` re-checks at delivery time that the recipient still has an ACTIVE membership in the company and still holds the event permission. An ineligible recipient is marked FAILED. In-app rows created at notify time are not re-checked (section 9).
- **Billing frontend**: navigation and routes use the `billing.view` / `billing.manage` union. The Billing and Modules pages derive controls from the same permissions, load history only with `billing.view`, and allow checkout only with `billing.manage`.
- **Delegation guard** (section 5): `backend/apps/authorization/services/delegation.py`.
- **Deployment gate** (section 6): migration 0007 gate step, read-only command `verify_billing_authorization`, release script `scripts/deploy/release.sh`.

---

## 2. Git history findings

Question: `HEAD` on `plan/ui-redesign` moved from `1a064db` to `ede36dc`. What changed, and does it mix Phase 4 with the UI redesign?

Verified with `git merge-base --is-ancestor` and `git log`:

- `ede36dc feat(ui): implement Pulse redesign` (author `rahilaaaa`, 2026-12-22 23:23:39) is a commit on `plan/ui-redesign`. Its parent is `1a064db feat: integrate granular HRMS frontend authorization`. `ede36dc` is an ancestor of `HEAD`, and no commit follows it. The history was not rewritten.
- Reflog: `1a064db` was HEAD at 21:55; the branch was checked out from `feat/project-management` at 22:22; `ede36dc` was created at 23:23. This work did not run `git commit`.
- `ede36dc` changes 131 files and **no backend files**.
- It contains the redesign (design-system docs and screenshots, theme CSS, fonts, `WorkspaceShell.tsx`, `ThemeSwitch.tsx`, page stylesheets) **and** Phase 4 frontend work: `frontend/src/app/App.tsx`, `frontend/src/app/navigation/access.ts`, `frontend/src/features/authorization/pages/RolesPage.tsx`, `frontend/src/features/authorization/roleEditRules.ts`, `frontend/src/features/billing/billingAccess.ts`, `frontend/src/features/billing/pages/BillingPage.tsx`, `frontend/src/features/modules/pages/ModulesPage.tsx`, `frontend/tests/core-authorization-access.test.cjs`, `frontend/tests/role-edit-rules.test.cjs`. It also contains previously unrelated modifications (`DashboardLayout.tsx`, `SidebarGroup.tsx`, `ProjectDetailsPage.tsx`).
- Files changed by both the redesign and Phase 4 (for example `RolesPage.tsx`, `BillingPage.tsx`, `ModulesPage.tsx`, `App.tsx`) contain mixed hunks. They cannot be separated without rewriting history, which was not done.
- `git diff HEAD -- frontend` is empty, so the frontend working tree equals the committed combined source. Frontend checks in section 10.2 therefore cover the committed Phase 4 frontend.

### Remaining Phase 4 changes, isolated for a later checkpoint (not committed)

Backend, modified (tracked): `apps/authorization/` (`catalog.py`, `controllers/roles.py`, `serializers.py`, `services/membership_roles.py`, `services/provisioning.py`, `services/roles.py`, two management commands, and four tests), `apps/billing/` (`controllers/payments.py`, `controllers/subscriptions.py`, `permissions.py`, `tests/test_pricing.py`), `apps/companies/` (`controllers/profile.py`, `permissions.py`), `apps/company_modules/tests/test_hrms_leave_concurrency.py`, `apps/invitations/services/acceptance.py`, `apps/invitations/services/management.py`, `apps/memberships/services/members.py`, `apps/notifications/` (`core_events.py`, `email_outbox.py`, `events.py`, two tests).

Backend, new (untracked): `apps/authorization/migrations/0006_billing_permissions.py`, `0007_legacy_admin_billing_transition.py`, `apps/authorization/reserved.py`, `apps/authorization/services/delegation.py`, tests `test_billing_grants.py`, `test_missing_actor_and_delegation.py`, `test_privilege_escalation.py`, `test_role_editing_rules.py`; `apps/billing/management/commands/verify_billing_authorization.py`, `apps/billing/tests/test_billing_permissions.py`, `apps/companies/test_profile_authorization.py`, `apps/notifications/tests/test_delivery_eligibility.py`.

Other untracked: `scripts/deploy/release.sh`, `scripts/qa/phase4-core/`, and the audit documents under `docs/audits/`.

Options for the user, who decides: (a) keep `ede36dc` as is and treat the frontend as combined; (b) rewrite the branch to split it, which needs explicit approval because it changes history; (c) commit the backend Phase 4 set as a new commit after acceptance.

Action taken: none to git. No reset, rebase, checkout, stash or discard.

---

## 3. Legacy billing role: provenance, collision, idempotency and reversal

Migration `0007_legacy_admin_billing_transition`:

- **Scope**: one role per company, slug `legacy-billing-administrators`, name "Legacy Billing Administrators", `is_system=False`, `is_protected=False`. It holds `billing.view` and `billing.manage` only.
- **Assignment**: only to ADMIN memberships of that company that exist when the migration runs (any status; only ACTIVE memberships get effective rights, because the resolver counts only ACTIVE memberships). Shared roles and non-ADMIN memberships are not changed. Assignments never cross companies.

### Provenance

A role with the legacy slug is treated as migration-owned **only because the slug is reserved**, not because of its description.

- `apps/authorization/reserved.py` reserves the legacy slug and the slugs of every system role definition. `CreateCompanyRoleSerializer` rejects those names on create, and `update_company_role` rejects a rename to them (error: "This role name is reserved."). Users therefore cannot create a role with the legacy slug through the API.
- The description is not used as proof of ownership. It is still written, but the forward step never reuses an existing role.

### Collision handling

- **Forward**: if any role with the legacy slug exists in a company, the migration stops with a RuntimeError naming the company. No role is reused, renamed or granted. This covers person-made roles created before the reservation, and system roles. An operator must rename or remove that role and rerun.
- Residual risk: a role created by a user before this release with that slug is refused at forward time, so the deployment stops. That is the intended fail-closed result, and it is visible rather than silent.

### Idempotency

- A second forward run on a database that already has the migration's role **refuses** (RuntimeError) and writes nothing. The earlier "reuse on rerun" behaviour was removed because it could not distinguish the migration's role from a user's.
- Re-running after a successful reversal recreates the role from scratch, since reversal removed it (section 3, reversal).

### Reversal safety

`revoke_legacy_admin_billing` removes only what the forward step could have granted:

- It targets roles with the legacy slug, `is_system=False` and `is_protected=False`. Any other role with that slug is not touched.
- It deletes the two billing grants from those roles only.
- It deletes MembershipRole rows on those roles only where the membership is ADMIN. Assignments of non-ADMIN members stay.
- It deletes the role only if nothing else remains on it (no other permission grants and no assignments).

Tests: `LegacyRoleCollisionTests` (person-made role refused, no grants; reverse keeps the person-made role and its assignments; grant never reuses an existing slug), `LegacyAdminTransitionTests` (ADMIN-only, shared-role holders not granted, pending admin gets billing only when activated, one role per company, second run refuses without changing counts), `LegacyReverseSafetyTests` (reverse keeps extra permissions and non-ADMIN assignments; a system role with the exact description and slug is not touched), `ReservedRoleNameTests` (create and rename to the reserved slug refused; system slugs reserved).

### Migration 0006

`register_billing_permissions` refuses rows owned by another source. `grant_company_admin` is additive. `revoke_company_admin` removes only the two billing grants and deactivates the rows (it does not delete them).

QA evidence: `p4-legacy-admin` (Alpha) and `p4-beta-legacy-admin` (Beta) have billing after the staged migration; `p4-billing-read` has billing in Alpha only; the two holders of `Finance Ops` have `billing.view` only (section 10.2).

---

## 4. Concurrency test change: root cause

`apps/company_modules/tests/test_hrms_leave_concurrency.py` had `reset_sequences = True`. It now has `reset_sequences = False`. This is accepted (section 0).

Root cause, from Django's source and by experiment:

1. Django's `TransactionTestCase` with `reset_sequences = True` runs `setval(<seq>, 1, false)` on **every** sequence in `_fixture_setup`, without checking whether rows exist (`django/db/backends/postgresql/operations.py`, `sequence_reset_by_name_sql`). The next insert then receives id 1.
2. Migration 0006 inserts the two billing permission rows. They exist in every test database from migration time, so this class fails on the first insert after the reset.
3. Its setUp inserts a permission, gets id 1, and fails with `duplicate key ... authorization_permissions_pkey (id)=(1)`.

Evidence: HEAD (no billing rows) passes 4/4; with 0006 and `reset_sequences = True` it fails in isolation; with `reset_sequences = False` it passes 4/4.

Why this is correct: the class still truncates all tables between tests; only the sequence restart is skipped. The test does not depend on literal ids. No application or migration defect was found.

---

## 5. Delegation contract and privilege escalation

### 5.1 Method and earlier findings

Synthetic accounts in a disposable test database (`test_pulse_qa_phase4_core`, created and destroyed by Django's test runner). Tests call the real HTTP API with `force_authenticate`, and each asserts the secure outcome. Test module: `backend/apps/authorization/tests/test_privilege_escalation.py`.

Before remediation (actor `editor`: `roles.view`, `roles.permissions.view`, `roles.permissions.update`, `roles.assign`, `users.view`; no billing permission; not owner):

| Scenario | Endpoint | Before fix | Verdict |
|---|---|---|---|
| Add `billing.manage` to the actor's own role | `PUT /api/authorization/roles/<own>/permissions/` | **200**; actor gained `billing.manage` | **Confirmed self-escalation** |
| Assign a role containing `billing.manage` to another member | `PATCH /api/memberships/members/<id>/` with `role_ids` | **200**; member gained `billing.manage` | **Confirmed escalation via another member** |
| Add `billing.manage` to another custom role | `PUT /api/authorization/roles/<id>/permissions/` | 200 only because the target already held it (test setup flaw) | Test corrected. Not an escalation. |
| Self-assign a role | `PATCH` own membership | 403 (existing self-check) | Blocked |
| Modify protected `company-admin` permissions | `PUT` | refused | Blocked |
| Assign protected role to a member | `PATCH` | refused | Blocked |
| Create a role without `roles.create` | `POST /api/authorization/roles/` | 403 | Blocked |
| Cross-company role permission edit / membership update | `PUT` / `PATCH` | 404 | Blocked |

The invitation path (`POST /api/invitations/`) assigned custom roles without checking the inviter's permissions. **This was established by code reading and covered by new tests; it was not reproduced before the fix.**

Classification: confirmed unauthorized privilege escalation, treated as a Phase 4 acceptance blocker and remediated.

### 5.2 Approved rule

An actor may grant a permission only if it effectively holds that permission (`get_company_permissions`, which includes the owner bypass). The actor also needs the delegation or management permission for the operation, as before. Only **additions** are checked. Removals and demotions cannot increase privilege and are not restricted.

### 5.3 Where the rule is enforced

| Path | Check | Where |
|---|---|---|
| Replace role permissions (`PUT /api/authorization/roles/<id>/permissions/`) | every permission newly added to the role | `services/roles.py` `replace_role_permissions(actor_user=...)` |
| Assign roles to a member (`PATCH /api/memberships/members/<id>/` with `role_ids`) | every permission of each newly assigned role | `services/membership_roles.py` `replace_membership_roles(actor_user=...)`, called from `memberships/services/members.py` |
| Create invitation (`POST /api/invitations/`) | every permission of each offered role | `invitations/services/management.py` `create_invitation(invited_by=...)`; refusal returned as 400 on `role_ids` |
| Accept invitation | re-check of the **inviter's current** authority for the roles being assigned, at acceptance time | `invitations/services/acceptance.py` `accept_invitation` |

Shared helper: `apps/authorization/services/delegation.py` `assert_actor_can_grant`. Refusal message: "You cannot grant permissions you do not hold: <codenames>".

The invitation service has **no role-change endpoint**: the only invitation endpoints are create, resend and revoke (verified by route listing). Role changes on an invitation therefore happen only through create.

### 5.4 Missing actor: fail closed, explicit trusted operations

- `replace_role_permissions`, `replace_membership_roles` and `create_invitation` **require** the actor. The argument has no default. `assert_actor_can_grant` raises when the actor is `None` or unsaved, **before** any other check, and this applies to removal-only requests too.
- `accept_invitation` takes the inviter from the invitation row (`invited_by` is non-null), so there is no optional actor in that path.
- There is no bypass flag and no implicit trusted mode.
- Trusted internal functions are renamed so their intent is visible: `trusted_assign_permissions_to_role` and `trusted_remove_permissions_from_role` (previously `assign_permissions_to_role` and `remove_permissions_from_role`). Their docstrings state they must not be called from a request handler. A grep of `apps/` shows no request-handler callers.
- Provisioning (`provision_company_system_roles`) is trusted company setup. It has no actor and is not reachable from a request.

### 5.5 Indirect escalation through existing role holders

Checked by reasoning and by tests:

- **Editing a role you hold**: adding a permission requires holding it, so a holder cannot raise a role above its own level.
- **Editing another role and assigning it**: assignment checks every permission of the role against the actor, so a role that the actor could not grant directly cannot be granted by assignment.
- **Self-assignment**: refused (existing rule).
- **Protected roles**: company-admin is not editable and not assignable.
- **Non-protected system roles** (`legacy-admin`, `basic-member`) are editable only with the same grant rule.
- **Demotion** is not restricted (section 9).

### 5.6 Concurrency

- The grant path locks the actor's membership rows and the actor's roles (`SELECT ... FOR UPDATE`, `lock_actor_authority`) before reading the actor's permissions. Locks are taken in primary-key order.
- A concurrent revocation that takes the same row locks either commits first, so the grant sees the reduced authority and is refused, or waits until the grant has finished.
- **Limit:** the grant path serializes only against revocations that take these same locks. Not every status-change or role-deletion path in the codebase was checked for this. A revocation that does not take the locks is not serialized with a grant. A lock-order deadlock is possible; PostgreSQL aborts one transaction, which is then reported as an error. No retry is implemented.
- **Test coverage:** the sequential revocation-then-grant cases are tested (`RevocationThenGrantTests`). A threaded race test was **not** written, so the concurrency property is argued from the locking design, not demonstrated under contention.

### 5.7 Tests

- `test_privilege_escalation.py`: the confirmed escalations are refused with the message asserted; the legitimate-delegation scenarios (owner bypass; delegator grants a held permission; delegator assigns a role it holds; delegator removes a permission it does not hold) succeed; invitation refused for unheld permissions with no invitation row written, allowed for held permissions.
- `test_missing_actor_and_delegation.py` (new): missing actor refused for role-permission grant, role-permission removal, membership-role grant, membership-role removal and invitation creation; owner actor still allowed. Revocation-then-grant refused for role permissions and for membership roles. Invitation acceptance refused once the inviter is no longer an active member, and allowed while the inviter still holds the permissions.
- `test_role_api.py`: `test_company_admin_can_replace_role_permissions` now gives the actor the permissions it grants (it previously granted `hr.*` permissions it did not hold).
- Service tests (`test_role_permission_services.py`, `test_membership_role_services.py`, `test_role_editing_rules.py`) pass an owner actor explicitly.

### 5.8 Callers audit

| Function | Callers (non-test) | Actor source | Guard |
|---|---|---|---|
| `replace_role_permissions` | `apps/authorization/controllers/roles.py` | `request.user` | Yes, required |
| `replace_membership_roles` | `apps/memberships/services/members.py` (`update_company_member`) | `request.user`, passed through | Yes, required |
| `create_invitation` | `apps/invitations/controllers/management.py` | `request.user` as `invited_by` | Yes, required |
| `accept_invitation` | invitation acceptance controller | inviter from the invitation row | Yes, re-checked |
| `trusted_assign_permissions_to_role`, `trusted_remove_permissions_from_role` | none in request code | none (trusted) | Not applicable |
| `provision_company_system_roles` | company provisioning | none (trusted) | Not applicable |
| `MembershipRole` direct writes | provisioning (owner, trusted); acceptance (now gated); tests | — | Acceptance gated |
| Data migrations | own code, not the services | — | Not applicable |

---

## 6. Deployment gate: enforced by migration and release order

### 6.1 Enforcement

- **Migration 0007 ends with a gate step** (`verify_billing_ready`, a `RunPython` operation after the forward step). It aborts the migration if any of these is false:
  - both billing permission rows exist, are active, and have source `core`;
  - every company's protected `company-admin` role holds both billing grants;
  - every ADMIN membership holds the legacy billing role in its own company.
- **Atomicity and recovery**: each migration is its own transaction on PostgreSQL. Migration 0006 is committed before 0007 starts. If 0007 aborts, its forward step and the gate are rolled back together, so the database stays at 0006 applied, 0007 not applied. Fix the reported condition and run `migrate` again. Migration 0007 refuses to run if the legacy slug is already taken in a company (section 3), so a rerun after an operator fix is safe.
- **Release order**: `scripts/deploy/release.sh` runs `manage.py migrate --noinput`, then `manage.py verify_billing_authorization`, and starts the application (`exec`) only when both succeed (`set -e`). A failed step stops the release before any application process is started, so new billing guards do not receive traffic against an unmigrated or unverified database.
- **Read-only command**: `manage.py verify_billing_authorization` runs the same checks, with counts and company ids, and exits non-zero on failure. It writes nothing.
- **Protected roles**: the release script does not provision or rewrite protected roles. Provisioning of a company's `company-admin` role is a separate, reviewed step (section 6.3).

### 6.2 Test results on disposable databases

Unit tests (`MigrationDeploymentGateTests`, `LegacyRoleCollisionTests`, `BillingDeploymentGateTests`) cover each gate condition plus the ready state.

Staged database run, `pulse_qa_phase4_core` (QA only):

1. Reverse to `authorization 0005`.
2. Register core and plugin permissions; seed HRMS and Phase 4 data; provision every company.
3. Emulate the pre-Phase 4 protected role by removing the two billing grants.
4. `migrate`: 0006 applied, 0007 applied, gate passed.
5. `verify_billing_authorization`: exit 0, "ready for permission-based enforcement".

Gate scenarios, `pulse_qa_phase4_gate` (`scripts/qa/phase4-core/gate_scenarios.py`). The gate database was dropped and recreated before this run, so no state from earlier runs is reused. Result: **see section 10.2**.

Scenarios:

- G1: migration refuses a company without a provisioned company-admin role.
- G2: migration completes after provisioning; verify passes.
- V1: verify detects a missing protected grant.
- V2: verify detects an incomplete legacy transition (ADMIN without the legacy role).
- V3: verify detects a missing permission row.
- V4: verify detects an inactive billing row.
- Restored state: verify passes.

### 6.3 Prerequisite: provisioning per company

Every company needs a protected `company-admin` role before deployment. Companies created without provisioning (for example, the Phase 3C seed companies) block the gate. Provisioning goes through `provision_company_system_roles`, which also synchronizes the protected role to policy and removes stale permissions from it. It is not a bulk, additive command. Run it per company after review. Do not run it against the persistent database without a dry run and approval.

---

## 7. Browser acceptance checklist (NOT RUN)

**Nothing in this section has been executed. Do not record any item as passed on the basis of this document.**

Setup:

- Open `http://localhost:5180` (frontend) in a normal browser window. The backend API is `http://127.0.0.1:8100/api`.
- Log in with the account in the table, using the QA password from the password file outside the repository. Do not write the password into notes or screenshots.
- Accounts `p4-*@qa.invalid` belong to `QA Phase4 Alpha` (company id 3) unless marked Beta (company id 4). Use the company switcher where the table says so.
- Some scenarios change QA data (roles, memberships). Each row says how to restore the state. Restoring is done by rerunning `seed_phase4_core.py` (section 8), which resets the `p4-*` accounts.
- Record for each row: date, account, company, observed result, pass or fail, and a screenshot reference kept outside the repository.

Scenarios 1–17 are the original checklist. Scenarios 18–27 cover permission delegation.

| # | Account and company | URL | Action | Expected |
|---|---|---|---|---|
| 1 | `p4-owner@qa.invalid` (Alpha) | `/billing` | Open Billing | Full page; history loads; cancel and renew visible |
| 2 | `p4-billing-read@qa.invalid` (Alpha) | `/billing` | Open Billing | History visible; read-only banner; no cancel, renew or checkout |
| 3 | `p4-billing-manage@qa.invalid` (Alpha) | `/billing` | Open Billing | Manage card, link to Modules; no history request in the network panel |
| 4 | `p4-billing-manage@qa.invalid` (Alpha) | `/modules` | Paid module | Checkout available; history not fetched |
| 5 | `p4-no-billing@qa.invalid` (Alpha) | `/billing` | Open directly | Access denied; no billing request |
| 6 | `p4-no-billing@qa.invalid` (Alpha) | `/modules` | Paid module | Subscribe disabled with explanation |
| 7 | `p4-custom-billing@qa.invalid` (Alpha) | `/billing` | Open Billing | Read-only, as "Finance Ops" grants `billing.view` only |
| 8 | `p4-billing-read@qa.invalid` (Alpha, then switch to Beta) | `/billing` | Open Billing in each company | Allowed in Alpha; denied in Beta |
| 9 | `p4-details-view@qa.invalid` (Alpha) | `/company-details` | Open | Full profile shown |
| 10 | `p4-settings-update@qa.invalid` (Alpha) | `/company-details` | Open directly | Access denied |
| 11 | `p4-role-manager@qa.invalid` (Alpha) | `/roles` | Open `legacy-admin` | Rename and permission edit available; delete not available |
| 12 | `p4-role-manager@qa.invalid` (Alpha) | `/roles` | Open `company-admin` (protected) | Read-only; no rename, permission edit or delete |
| 13 | `p4-role-manager@qa.invalid` (Alpha) | `/roles` | Add `billing.manage` to a role | Refused: "cannot grant permissions you do not hold" |
| 14 | `p4-owner@qa.invalid` (Alpha) | `/roles` | Add `billing.manage` to `p4-finance-ops` | Allowed (owner). Restore: remove it again |
| 15 | `p4-pm-member@qa.invalid` (Alpha) | `/projects/overview` | Open | Projects and overview visible; no settings |
| 16 | `p4-legacy-admin@qa.invalid` (Alpha) | `/billing` | Open | Full access (transition role) |
| 17 | `p4-beta-owner@qa.invalid` (Beta) | Company switcher from Alpha | Switch to Beta | Workspace switches; Beta data only |
| 18 | `p4-delegator@qa.invalid` (Alpha) | `/roles` | Open own role `p4-delegator-role`; add `billing.manage` | Refused: "You cannot grant permissions you do not hold: billing.manage"; after reload the role is unchanged |
| 19 | `p4-delegator@qa.invalid` (Alpha) | `/roles` | Open `p4-finance-ops`; add `billing.manage` | Refused with the same message; role unchanged |
| 20 | `p4-delegator@qa.invalid` (Alpha) | `/users` | Assign `p4-billing-manager` to `p4-no-billing@qa.invalid` | Refused with the same message; `p4-no-billing` unchanged |
| 21 | `p4-delegator@qa.invalid` (Alpha) | `/users` | Assign `p4-finance-ops` (holds `billing.view`) to `p4-no-billing@qa.invalid` | Allowed. Restore: remove `p4-finance-ops` from `p4-no-billing` |
| 22 | `p4-delegator@qa.invalid` (Alpha) | `/users` | Assign any role to your own membership | Refused (self-assignment) |
| 23 | `p4-delegator@qa.invalid` (Alpha) | `/users` | Remove `p4-billing-manager` from `p4-billing-manage@qa.invalid` | Allowed (removal is not restricted). Restore: owner reassigns it |
| 24 | `p4-delegator@qa.invalid` (Alpha) | `/users` | Assign the protected `company-admin` role to `p4-no-billing@qa.invalid` | Refused (protected role) |
| 25 | `p4-role-manager@qa.invalid` (Alpha) | `/roles` | Open own role `p4-role-manager`; add `billing.view` | Refused: not held |
| 26 | `p4-inviter@qa.invalid` (Alpha) | `/users` | Invite `qa-invitee-1@qa.invalid` with role `p4-basic` | Invitation created |
| 27 | `p4-inviter@qa.invalid` (Alpha) | `/users` | Invite `qa-invitee-2@qa.invalid` with role `p4-billing-manager` | Refused: "cannot grant permissions you do not hold: billing.manage"; no invitation row |

Notes for scenarios 18–27:

- The server is the enforcement point. If the UI hides or disables the option, the server refusal is still what matters, so also try the action when it is offered.
- Scenario 26 creates an invitation. Do not accept it in the browser; invitation acceptance is covered by automated tests (`InvitationAcceptanceAuthorityTests`). Revoke the invitation after the check.
- Invitation acceptance after an inviter loses authority has **no manual scenario**. It is covered only by automated tests in this run.
- Concurrent revocation during a grant has **no manual scenario**. It is covered only by sequential automated tests (section 5.6).

---

## 8. QA environment status

- Database: `pulse_qa_phase4_core`, migrated to head, seeded. Phase 4 seed rerun with the delegation personas added: 2 companies, 17 `p4-*` accounts, 117 permission rows (20 core, 97 plugin).
- Backend: `http://127.0.0.1:8100/api` (Django `runserver --noreload`, `qa_settings`). Restarted after the code changes in this phase.
- Frontend: `http://localhost:5180` (Vite; `VITE_API_BASE_URL=http://localhost:8100/api` passed on the command line; the frontend `.env` file was not changed).
- Gate database: `pulse_qa_phase4_gate` (dropped and recreated for section 6.2).
- Password: not in the repository. It is stored in a file outside the repository (`<user profile>/.pulse-qa/phase4.env`) and loaded into the environment. The seeds reset the password for every QA account they manage.
- Re-seeding: `seed_phase4_core.py` is idempotent. `scripts/qa/hrms-phase3c/seed_qa.py` is **not** rerunnable on a database that already has its attendance rows (it fails with `hrms_attendance_one_open_per_employee`). Its accounts already exist and were not reseeded in this run.
- Probe: `scripts/qa/phase4-core/probe_phase4_core.py` (read-only; only login and token-refresh POSTs). Result: **see section 10.2**. HRMS returns 403 for Alpha accounts because the HRMS module is not installed in Alpha; that is module entitlement, not an authorization fault.
- Database isolation: every script refuses names that are not `pulse_qa_*`, refuses the persistent database name, and refuses `test_` prefixes (`qa_guard.py`).

---

## 9. Remaining limitations

1. **Manual browser acceptance not run** (section 7).
2. **Persistent-database protected-role check** (read-only comparison of protected role grants with policy) was refused by the auto-mode classifier earlier and was not retried. It remains a separate approval gate. Nothing in this phase touched the persistent database.
3. **Concurrency** is argued from the locking design and tested sequentially. No threaded race test exists. Lock-order deadlocks abort one transaction; no retry is implemented.
4. **Demotion is unrestricted**: a role administrator can remove roles or permissions from others (not an escalation).
5. **In-app notification rows** are created at notify time and are not re-checked; only email delivery is re-checked.
6. **Role-name checks remain** in onboarding completion (`apps/companies/services.py`) and module lifecycle (`apps/company_modules/services/lifecycle.py`). Out of scope.
7. **ADMIN memberships created after deployment** get no billing from a legacy rule; they need an explicit billing role. The gate command reports them as not ready if run after deployment.
8. **Pre-release roles with the legacy slug** block the migration (section 3). An operator must rename or remove them first.
9. **Update-only Company Details users** cannot reach the page because the route requires `company.settings.view` (D3 decision).
10. **`COMPANY_PERMISSIONS` and `NAV_CATALOG`** are unused and left as-is (D4). Retiring them is deferred.
11. **Permission sync command** (`sync_system_role_permissions`) deletes stale grants; use only after a dry run.
12. **Provisioning per company** rewrites the protected role to policy; run only after review (section 6.3).
13. **Git history** mixes the redesign and Phase 4 frontend in `ede36dc` (section 2).
14. **Frontend**: the `/users` invitation scenarios depend on how the invite form presents roles; the server refusal is the enforced behaviour.
15. **Phase 5 is not started.**

---

## 10. Test evidence

### 10.1 Unified backend regression

Command (run on the final source, after the delegation and migration changes):

```
manage.py test apps.authorization.tests apps.company_modules.tests apps.notifications.tests apps.memberships apps.companies apps.platform_admin.tests apps.plugin_manager.tests apps.billing.tests apps.accounts.tests apps.invitations apps.common pulse_plugin_project_management.tests --noinput -v 2
```

Result: **Ran 742 tests, OK (skipped=2)**, exit 0. Failures 0, errors 0. Runtime about 44 minutes.

The log also contains lines beginning `FAIL:` (for example "1 of 2 companies lack a billing grant on Company Admin"). These are printed by `verify_billing_authorization` in negative-path tests (`BillingDeploymentGateTests`, `MigrationDeploymentGateTests`) that deliberately break fixtures. They are not test failures: the runner reports `FAIL` only for failed assertions, and the summary shows 0 failures.

Skipped tests (verbose run, exact identities):

1. `pulse_plugin_project_management.tests.test_malware_scanning.RealClamAVIntegrationTests.test_real_daemon_flags_eicar_and_passes_clean_text`: requires `PULSE_PM_CLAMAV_INTEGRATION=1` and a reachable clamd.
2. `pulse_plugin_project_management.tests.test_phase6_scenarios.RealEvidenceWorkflowScenario.test_scan_changes_resubmission_and_approval`: requires a real clamd (same gate).

Both are environment-gated integration tests and were not run because no clamd daemon is available here.

### 10.2 Focused and static checks

- Focused run 1 (privilege escalation, role API, role permission and membership service, role editing, billing grants, invitations, memberships, billing, companies): `Ran 201 tests`, 21 errors. All 21 were `TypeError: ... missing 1 required keyword-only argument: 'actor_user'` in the three service test modules that still called the functions without an actor. Those modules were updated, and no other module in the run failed.
- Focused run 2 (edited service modules plus the new missing-actor module): one failure caused by a regex over-matching `MembershipRole.objects.create(membership=...)` calls. It was corrected and the modules were rerun.
- Focused run 3 (role permission services, membership role services, role editing rules, missing actor and delegation): `Ran 42 tests, OK`.
- `billing_grants` module (after the legacy-role test rewrite): `Ran 29 tests, OK`.
- `manage.py check`: no issues.
- `manage.py makemigrations --check --dry-run`: no changes detected.
- Gate scenarios on a freshly created `pulse_qa_phase4_gate` (run 2, after fixing the V2 restore step in `gate_scenarios.py`): **8 of 8 pass**, `failed: 0`. Scenarios: G1, G2 (migration and verify), V1–V4, restored. The first attempt on a reused database failed at the V2 restore step because the script re-ran the forward migration function, which now correctly refuses an existing role. That was a script defect, fixed; the migration was not changed.
- Read-only probe on `http://127.0.0.1:8100/api` (run after the QA reseed and backend restart): the results match the expected matrix in the README for every persona.
  - `p4-owner` (Alpha): billing, profile, roles, permission catalogue, members and Project Management all 200.
  - `p4-billing-read` (Alpha): billing 200, every other endpoint 403. In Beta (`p4-billing-read@4`): billing 403.
  - `p4-billing-both` (Alpha) and the two `Finance Ops` holders: billing 200 (the two holders of `Finance Ops` read billing only, which is the expected result for a `billing.view`-only role).
  - `p4-billing-manage` and `p4-no-billing` (Alpha): billing 403 for both, as the history read requires `billing.view`.
  - `p4-details-view` (Alpha): profile 200, billing 403. `p4-settings-update` (Alpha): profile 403.
  - `p4-role-manager` (Alpha): roles, permission catalogue and members 200, billing 403.
  - `p4-pm-member` (Alpha): Project Management 200, billing 403.
  - `p4-legacy-admin` (Alpha): billing 200. `p4-beta-owner` (Beta): all 200. `p4-beta-billing` and `p4-beta-legacy-admin` (Beta): billing 200.
  - HRMS endpoint returns 403 for every Alpha and Beta account because the HRMS module is not installed there. `qa-company-reader` and `qa-own-employee` (company 1) return 200.
  - The probe does not cover `p4-delegator` or `p4-inviter`. Those accounts are exercised by the manual scenarios 18–27.
- `scripts/deploy/release.sh`: not executed against a real start command. Its ordering is checked by reading only.
- Frontend (committed combined source; `git diff HEAD -- frontend` empty; no frontend files changed in this phase). These results are **from earlier in this phase**, on the same source, and were not rerun in this final pass:
  - `npx tsc -b`: exit 0.
  - `npm run build`: exit 0.
  - `npx oxlint src`: 0 errors, 44 warnings, equal to the pre-change baseline.
  - Node scenario tests: `core-authorization-access`, `role-edit-rules`, `navigation-access`, `hrms-access-scenarios`, `hrms-attendance-controls`, `appearance`: all exit 0.
- `git diff --check`: line-ending notices only (earlier run).

---

## 11. Deployment and rollback

### Deployment

1. Confirm every company has a protected `company-admin` role (section 6.3). Provision missing ones after review.
2. Confirm no company has a role with slug `legacy-billing-administrators` (section 3). Rename or remove any such role first.
3. Run `scripts/deploy/release.sh <start command>`. It runs `migrate`, then `verify_billing_authorization`, then starts the application only if both succeed. Migration 0006 registers billing and grants the protected role; migration 0007 transitions ADMIN memberships and runs the gate.
4. A failed step stops the release. Fix the reported condition and rerun the script. The database stays at the last committed migration.
5. Do not run `sync_system_role_permissions` as part of this deployment.

### Rollback

1. Roll back the code, or stop serving the new code, before reversing migrations. The new code enforces billing permissions; reversing the grants while it is live denies billing to every non-owner.
2. `python manage.py migrate authorization 0005_remove_leave_decide_from_department_manager` reverses 0007 (removes only the migration's role, its billing grants and its ADMIN assignments; the role is deleted only if nothing else remains on it) and then 0006 (removes the two billing grants from `company-admin` and deactivates the billing rows; rows are not deleted).
3. Deploy the prior code.

The owner bypass keeps owners able to use billing through the new code; non-owner billing holders lose access as soon as 0006 is reversed.

---

## 12. Deviations from the plan

- D2 wording ("grant billing to the roles those memberships hold") was replaced by a dedicated transition role, because it would grant billing to every holder of a shared role. This follows the Phase 4 requirement.
- Company-status and billing email recipients are re-checked at delivery time, as the plan required.
- The privilege-escalation remediation (section 5) is an addition to the approved D1–D7 scope. It changes the grant contract for role permission edits, role assignments and invitations, for actors who are not owners. It was approved in final security acceptance.
- The legacy-role provenance rule (reserved slug, refuse on collision, no reuse) replaces the earlier description-based reuse. This is a stricter outcome than the first version approved in section 3 of the earlier acceptance.
- `actor_user` is required, not optional. The earlier version defaulted it to `None`, which skipped the check; that default is removed.
