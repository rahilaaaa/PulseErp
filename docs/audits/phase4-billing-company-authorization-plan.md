# Phase 4 Implementation Plan: Billing, Company Details, Protected Roles and Notification Authorization

Status: planning only. No Phase 4 code has been written, no grants changed, and no persistent database records modified.
Verified against: branch `feat/project-management`, HEAD `1a064db`, source read and persistent database inspected read-only on 2026-12-22.
Companion report: `docs/audits/phase4-persistent-authorization-assessment.md` (database findings and per-change impact counts).
Written for: engineers and reviewers who will approve and implement Phase 4.

## 1. Summary of verified findings

| # | Area | Current behaviour (source and database) | Phase 4 action |
|---|---|---|---|
| F1 | Billing API | Role-name guard (`owner` or `admin` membership) in `backend/apps/billing/permissions.py`, used by `controllers/subscriptions.py` and `controllers/payments.py`. Permissions are ignored. | Effective-permission guard (D1). |
| F2 | Billing UI | Nav entry has `permissions: []` (`frontend/src/app/navigation/access.ts`, line 26). `/billing` route unguarded (`App.tsx`, line 219). `BillingPage.tsx` makes no permission check. | Permission-gated nav, route and controls (D1, D2). |
| F3 | Company profile read | `CompanyProfileView` allows any active member to GET the full profile (`backend/apps/companies/controllers/profile.py`). The serializer exposes business email, phone, address, website and timezone. | Split minimal identity from full profile; gate the full profile (D3). |
| F4 | Company edit and notifications | Edits need `company.settings.update` (`backend/apps/companies/permissions.py`, line 13). Company-status notifications use `company.update` (`backend/apps/notifications/core_events.py`, line 77; `events.py`, line 133). | `company.settings.update` is canonical (D4). |
| F5 | Protected role grants | `company-admin` (protected) is provisioned without billing codenames (`backend/apps/authorization/services/provisioning.py`). | Explicit administrative grants (D5). |
| F6 | `OWNER_FLOOR` | Defined in `backend/apps/authorization/catalog.py`, line 195. No references anywhere in the repository except its definition. Its five codenames have no rows in the persistent database. | Remove (D7). |
| F7 | Role edit rules | Backend `replace_role_permissions` rejects only `is_protected` (`backend/apps/authorization/services/roles.py`, lines 203 to 216). The UI disables permission edits for every `is_system` role (`frontend/src/features/authorization/pages/RolesPage.tsx`). | `is_protected`-based rules in both API and UI (D6). |
| F8 | Billing notifications | Recipients selected by `billing.manage` (`core_events.py`, line 133). The core seed (`seed_core_permissions.py`) does not register billing codenames. | Keep the codename once rows exist; sequence with D2 (C8). |

Correction to the earlier audit: the billing and company links are not in `DashboardLayout.tsx`. They come from `frontend/src/app/navigation/access.ts`.

## 2. Database findings that shape the decisions

Full detail in the companion report. Key facts:

- One company, five active memberships (1 owner, 4 members). No admin memberships.
- Five roles: one protected system role (`company-admin`) and four custom roles. The `legacy-admin` and `basic-member` roles that migration 0002 creates are absent. The cause is not determined from code.
- **No billing permission rows** exist. A permission-only billing check would deny the owner. Order of operations matters (section 4).
- **No rows** exist for `company.update`, `company.logo.update`, `roles.manage`, `membership.invite` or `custom_entities.manage`.
- Only one custom role holds `company.settings.update`, and it is the same role that holds `company.settings.view`. Three members would lose full profile read under D3.
- Company-status notifications currently reach the owner only.

## 3. Final decisions D0 to D7

| ID | Decision | Recommended choice | Consequence on this database | Status |
|---|---|---|---|---|
| D0 | Read-only inspection of the persistent database | Done. Confirmed database `pulse`, read-only session enforced. | Results in the companion report. | **Complete** |
| D1 | Billing authorization model | Effective-permission guard: `billing.view` for reads, `billing.manage` for writes, resolved through `get_company_permissions` (owner bypass included). No runtime role-name fallback. Any legacy ADMIN membership receives billing grants through a reviewed migration, not at runtime. | Owner stays allowed once C3 and C4 precede C1. Without that order, the owner loses access (1 membership). | Needs approval |
| D2 | Billing grants and rows | Create `billing.view` and `billing.manage` as core permissions (C3). Grant both explicitly to `company-admin` (C4). For environments with legacy ADMIN memberships, the migration grants the same two codenames to the roles those memberships hold. | 2 new rows; 2 new grant rows on the protected role. Affects 1 membership (owner), with no change in outcome. | Needs approval (new permission definitions and data change) |
| D3 | Company Details read scope | Gate the full profile on `company.settings.view` (C5, C6). Minimal identity (`active_company`: `id`, `name`, `role`) stays available to every active member from the existing membership selection endpoint. No automatic grant of `company.settings.view` to existing roles. | 3 members lose the Company Details page and the contact and address fields. Workspace selection, navigation and onboarding are unaffected. | Needs approval |
| D4 | Canonical company update codename | `company.settings.update` for edits and for company-status notifications (C7). Existing `company.update` references in code are replaced; the catalog entry is retired in a later cleanup, not during Phase 4. | Company-status notifications gain 1 recipient (the custom-role member who can edit settings). | Needs approval (recipient change) |
| D5 | Protected-role grant set | Keep the five tracked grants. Add the two billing grants from D2. Do not create `company.update`, `roles.manage`, `membership.invite` or `custom_entities.manage` rows: those are not used by any remaining code after D7. | Owner only (bypass). No other membership changes. | Needs approval |
| D6 | Role editing restrictions | **`is_protected`-based**, as directed. Protected roles: no permission edits, no rename, no delete, no membership changes. Non-protected system roles: permission edits and rename allowed, deletion still blocked for any `is_system` role (existing backend rule). Backend and UI apply the same rule. | No effect on this database (no non-protected system roles exist). Recommendation changed from the earlier draft, which proposed read-only for all `is_system` roles, to follow this direction. Trade-off: where `legacy-admin` or `basic-member` exist, their permissions become editable in the UI. | Needs approval |
| D7 | `OWNER_FLOOR` | Remove. | No runtime effect. The five codenames have no rows; no code references the constant. `COMPANY_PERMISSIONS` is also unused but is out of scope; it can be reviewed in a separate cleanup. | Verified unused; remove with approval |

## 4. Change list with current behaviour, proposed behaviour, impact and tests

Counts refer to the persistent database (5 active memberships). Compatibility strategy and acceptance tests are listed per change.

### C3: Create billing permission rows
- **Current:** no `billing.view` or `billing.manage` rows.
- **Proposed:** add both as core permissions, active, with descriptions from the catalog.
- **Affected memberships:** 0.
- **Compatibility:** additive; no existing behaviour changes.
- **Acceptance tests:** seed command registers both codenames; migration is idempotent; `makemigrations --check` clean; a second run creates no duplicates.

### C4: Grant billing permissions to `company-admin`
- **Current:** protected role has no billing grants.
- **Proposed:** protected role gains `billing.view` and `billing.manage`.
- **Affected memberships:** 1 (owner, who already passes through the owner bypass).
- **Compatibility:** owner outcome unchanged. Any non-owner membership holding the protected role (none exist here) gains billing access, which must be confirmed before applying.
- **Acceptance tests:** migration grants both codenames to `company-admin` only; no other role receives them; owner access unchanged.

### C1: Effective-permission billing guard
- **Current:** `require_billing_admin` checks role name `owner` or `admin`, with membership status ACTIVE.
- **Proposed:** `require_billing_permission(request, "billing.view" | "billing.manage")`, resolved through `get_company_permissions`. Keep the ACTIVE check and the `request.company` scope. The `membership` must belong to `request.company`.
- **Affected memberships:** 1 (owner) if applied before C3 and C4. 0 if applied after.
- **Compatibility:** sequence C3, C4, then C1. Legacy ADMIN memberships are handled by the D2 migration in environments that have them.
- **Acceptance tests:**
  - owner allowed to read and write;
  - custom role with `billing.view` reads but cannot write (403);
  - custom role with `billing.manage` writes;
  - member denied (existing test in `test_pricing.py` kept);
  - suspended or pending membership denied;
  - membership in another company denied (tenant isolation);
  - a request with a company id in the body or query does not change which company is checked.

### C2: Billing nav, route and controls
- **Current:** nav `permissions: []`; route unguarded; `BillingPage` has no permission check.
- **Proposed:** nav `permissions: ["billing.view"]`; `/billing` wrapped in `ProtectedPermissionRoute` with a billing feature key; mutating controls disabled unless `billing.manage`.
- **Affected memberships:** 4 members lose a page they can open but not use. They see a permission notice on direct URL.
- **Compatibility:** route and nav follow the same codename as the API, so the three layers agree.
- **Acceptance tests:** navigation descriptor tests extended for billing; scenario tests for member (no nav, notice on direct URL), viewer (read-only), manager (actions enabled).

### C5 and C6: Company Details full-profile gating
- **Current:** `GET /companies/profile/` returns the full profile to any active member; the page is unguarded in `App.tsx` (line 215).
- **Proposed:**
  - `GET /companies/profile/` requires `company.settings.view` (403 otherwise).
  - `PATCH` keeps `company.settings.update`.
  - Minimal identity (`id`, `name`, `role` in `active_company`) is served by the membership selection endpoint and does not change.
  - Nav and route for Company Details require `company.settings.view`.
- **Affected memberships:** 3 lose the page and the full profile. Two keep it (owner and the custom-role member with `company.settings.view`).
- **Compatibility:** the only frontend consumer of `/companies/profile/` is `CompanyDetailsPage` (verified by search), so a 403 affects only that page. Onboarding uses separate endpoints. Workspace selection uses `active_company`.
- **Acceptance tests:**
  - member without `company.settings.view` receives 403 on GET and sees a notice on the page;
  - member with it reads all fields;
  - PATCH by a viewer returns 403; by an editor succeeds;
  - `active_company` (`id`, `name`, `role`) returned unchanged to all active members (contract test);
  - workspace selection and onboarding status tests pass unchanged;
  - cross-company profile access denied.

### C7: Company-status notifications use `company.settings.update`
- **Current:** `company.status_changed` uses `company.update`, which has no rows. Recipients = owner only.
- **Proposed:** recipients = holders of `company.settings.update`.
- **Affected memberships:** 1 gains the notification (custom-role member). Owner unchanged.
- **Compatibility:** this is an expansion of who receives company-status notices. It needs approval; the alternative is to keep owner-only by naming a dedicated codename.
- **Acceptance tests:** owner receives; PATCH-capable member receives; viewer does not; no recipient outside the company; dedupe unchanged.

### C8: Billing notifications
- **Current:** recipients = holders of `billing.manage` (owner only here).
- **Proposed:** unchanged codename. Once C3 and C4 exist, the recipient set is still owner only on this database.
- **Affected memberships:** 0.
- **Compatibility:** if C3 is applied without C4, the owner still receives via the owner rule, so no change.
- **Acceptance tests:** recipient set for a company with owner, admin-granted role, and member; a company with no `billing.manage` holder logs the gap rather than dropping silently.

### C9: `is_protected`-based role editing
- **Current:** backend rejects permission edits only for `is_protected`; UI disables permission edits for every `is_system` role.
- **Proposed:**
  - backend: protected roles reject permission edits, rename, delete and membership changes; non-protected system roles accept permission edits and rename; deletion is still rejected for any `is_system` role;
  - UI: mirror the same rules, using `is_protected` for everything except deletion, which uses `is_system`.
- **Affected memberships:** 0 on this database.
- **Compatibility:** if `legacy-admin` or `basic-member` exist elsewhere, their permissions become editable in the UI, matching the API.
- **Acceptance tests:**
  - API rejects permission replacement on protected role (existing test kept);
  - API accepts permission replacement on a non-protected system role;
  - API rejects deletion of any system role;
  - UI shows edit controls for non-protected system roles and hides them for protected roles;
  - membership changes on protected roles rejected.

### C10: Remove `OWNER_FLOOR`
- **Current:** unused constant in `catalog.py`, line 195.
- **Proposed:** remove.
- **Affected memberships:** 0.
- **Acceptance tests:** `manage.py check`; full authorization suite passes; a repository-wide search finds no reference.

### C11 and C12: Protected-role grant rules and minimal identity contract
- Covered by D5 (grants) and C5/C6 (identity). Tests: protected role grant set equals the expected set after migration; minimal identity contract test (see C5/C6).

## 5. Sequence and approval gates

Each step is separately approved. Nothing in the persistent database changes until its approval.

1. **C3**: create billing permission rows. Approval required (new permission definitions).
2. **C4 and D2 migration**: grant billing codenames to `company-admin` and to any role held by legacy ADMIN memberships. Approval required (data change). Dry run on a copy of the database first.
3. **C1**: switch the billing API to effective permissions. Verify on the copy that the owner keeps access.
4. **C2**: billing nav, route and controls. Frontend only.
5. **C5 and C6**: gate full Company Details. Approval required (3 memberships lose the page).
6. **C7**: switch company-status notifications to `company.settings.update`. Approval required (1 new recipient).
7. **C9**: `is_protected` role rules, API and UI. Approval required (rule change).
8. **C10**: remove `OWNER_FLOOR`. Approval required; no runtime effect.
9. Full regression (section 6).

## 6. Tenant isolation and regression

- Every new check resolves the membership through `request.company`, never through a client-supplied company id.
- Cross-company tests for each new endpoint and each notification recipient set.
- Regression set: backend full suite (billing, companies, authorization, notifications, company_modules), frontend node tests (`frontend/tests/*.cjs`), `tsc -b`, `npm run build`, `oxlint`, `makemigrations --check`, `manage.py check`.
- Manual scenarios with synthetic `@qa.invalid` accounts on a disposable `pulse_qa_*` database only, following the Phase 3C runbook. The persistent database is never used for tests.

## 7. Limitations

- Sample size is one company and five memberships. Outcomes are deterministic for this data but are not a general measure.
- The `legacy-admin` and `basic-member` roles are absent here; their effect is analysed from code only.
- Recipient eligibility uses the production `users_with_permission` helper, so it reflects current helper behaviour.
- Read-only is session-level, not role-level.
- Phase 3 HRMS items are unchanged by this plan.
