# 05 – Implementation Roadmap

No phase starts without approval. Exact file rows are in [03](03-file-migration-mapping.md), risks in [04](04-dependency-and-risk-analysis.md), and checks **V1–V8** in [06](06-validation-and-acceptance-plan.md#2-standard-checks).

## Rules for every phase

1. One branch and one pull request per phase, reviewed before the next phase starts.
2. Two kinds of commit, never mixed: **moves** (`git mv` plus import changes) and **extractions** (inline code becomes a function).
3. Run V1 after every file move. Run the phase's validation commands before review.
4. Update all callers in the same phase. No compatibility re-exports are left behind.
5. Change only imports, patch strings and logger strings in existing tests.
6. If a defect is found, record it in the defect register ([01, section 7](01-current-architecture-audit.md#7-problems-identified-not-fixed)) and leave it (D6).

**Standard validation** means V1, V2, V3, V5, V6 and V7. Each phase lists its additions.

**Standard rollback** means reverting the phase's pull request. No phase changes the schema, stored data, task names or environment variables, so a revert needs no data repair. After deploying or reverting, restart the API, the Celery worker and Beat.

## Order

The order you proposed fits the dependencies and is kept. Accounts depends least on other service code. Company setup, members, roles and invitations build on each other. Module lifecycle comes before billing because billing installs modules. HRMS comes after every core module it uses. The frontend is independent of the backend phases because no API changes.

| Phase | Modules | Main risk |
|---|---|---|
| 1 | Baseline, test discovery | Tests that nobody runs |
| 2 | accounts | Patch paths |
| 3 | companies, memberships | `HasActiveCompany`, locks |
| 4 | authorization, invitations | Expired state must be committed |
| 5 | plugin_manager, company_modules | Circular imports |
| 6 | billing | Payment and webhook flow |
| 7 | notifications | Tenant scope |
| 8 | HRMS plugin | Scope, locks, test discovery |
| 9 | platform_admin, common | Cross-tenant queries |
| 10 | frontend | CSS order |
| 11 | Whole project | – |

---

## Phase 1 – Audit and baseline

- **Objective:** a trusted baseline in which every existing test runs.
- **Affected modules:** `authorization/tests` only.
- **File movements:** none. Added `authorization/tests/__init__.py` (D2).
- **Required extractions:** none.
- **Import or configuration changes:** test files only. `test_module_permission_visibility.py` seeds core permissions in `setUp`, as deployment does (D7). `companies/tests.py` gains 7 characterization tests.
- **Dependencies:** decisions D1 to D7.
- **Risks:** the five corrected tests are the only changed tests; their assertions are unchanged.
- **Validation commands:** standard validation and V8. Store the V5, V7 and V8 output as the baseline.
- **Acceptance criteria:** 378 tests found and passing (371 existing plus 7 company setup characterization tests); system, migration, frontend checks pass; baseline files stored.
- **Rollback:** standard.
- **Status:** completed. Results are in [06, section 3](06-validation-and-acceptance-plan.md#3-expected-test-counts) and [01, section 8](01-current-architecture-audit.md#8-baseline-validation-results).

## Phase 2 – Accounts

- **Objective:** name the layers correctly and separate external calls.
- **Affected modules:** accounts. No other module imports its views; `invitations` imports `services.auth_cookies`, which stays.
- **File movements:** `views/` → `controllers/`; `services/{google_auth,email_sender,password_reset_email}.py` → `integrations/`; two test files → `tests/`. Keep the root `views.py` stub as specified in the [file mapping](03-file-migration-mapping.md#2-accounts) and D5.
- **Required extractions:** `ForgotPasswordSerializer` and `ResetPasswordSerializer` → `serializers/password_reset.py`.
- **Import or configuration changes:** `urls.py`; imports in `services/registration.py`, `services/password_reset.py` and `controllers/google_login.py`; patch strings in both test files.
- **Dependencies:** Phase 1.
- **Risks:** a wrong patch path; lost `csrf_protect` decorators; `models.py` must not move because a migration imports it.
- **Validation commands:** V4 for `apps.accounts`, then standard validation.
- **Acceptance criteria:** 31 accounts tests pass; `token_refresh.py` and `auth_cookies.py` contents are unchanged; snapshot identical.
- **Rollback:** standard.
- **Status:** completed. The Accounts suite passed all 31 tests and the full backend suite passed all 378 tests. The Accounts refresh controller, serializer and cookie helper matched their original source. The contract snapshot matched and all standard checks passed. See [Phase 2 validation results](06-validation-and-acceptance-plan.md#phase-2-validation-results).

## Phase 3 – Companies and Memberships

- **Objective:** move company setup and member management rules out of the views.
- **Affected modules:** companies, memberships; callers of their paths.
- **File movements:** companies `views.py` → two controllers. Memberships: three view files → `controllers/`, three serializer files → `serializers/`, `services.py` → `services/access_tokens.py`.
- **Required extractions:**
  - `companies/services.py`: `create_company_for_user`, `UserAlreadyHasCompany`
  - `memberships/services/members.py`: `update_company_member`
  - `memberships/repositories.py`: `company_member_queryset`, `get_membership_with_company`
- **Import or configuration changes:** both `urls.py` files; `controllers/selection.py` imports the suspended message from `permissions/company_access.py`.
- **Dependencies:** Phase 1, which added the company setup characterization tests ([06, section 4](06-validation-and-acceptance-plan.md#4-gaps-to-close-before-moving-risky-code)).
- **Risks:**
  - `HasActiveCompany` runs on every tenant request, so its change is a separate commit.
  - `update_company_member` must keep the check order: lock, own membership, protected role, role replacement, save, events. It must save even when only roles change, because that updates `updated_at` today. The controller must return the updated instance to the serializer so the response stays the same.
  - The 409 response must leave the atomic block without creating anything.
- **Validation commands:** V4 for `apps.companies apps.memberships apps.authorization apps.notifications`, then standard validation.
- **Acceptance criteria:** 25 existing memberships tests pass unchanged; company setup tests pass before and after; the unused `HasActiveCompany` in `permissions/__init__.py` stays (D5 deferred).
- **Rollback:** standard. The `HasActiveCompany` commit can be reverted alone.
- **Status:** completed. All seven original company setup tests and the new provisioning rollback test passed before and after extraction. All 25 memberships tests, 145 dependency tests and 379 backend tests passed. The route snapshot and standard checks passed. The work remains in the unstaged working tree. See [Phase 3 validation results](06-validation-and-acceptance-plan.md#phase-3-validation-results).

## Phase 4 – Authorization and Invitations

- **Objective:** split the two largest service files by responsibility.
- **Affected modules:** authorization, invitations; callers in companies, memberships and company_modules.
- **File movements:** authorization `views.py` → two controllers, `services.py` → three modules, `provisioning.py` → `services/provisioning.py`. Invitations `views.py` → two controllers, `services.py` → three service modules plus `integrations.py`.
- **Required extractions:**
  - `authorization/repositories.py`: `company_roles_with_permissions`, `active_permissions_for_modules`
  - `invitations/repositories.py`: `company_invitations`, `lock_invitation_by_token_hash`
  - `invitations/services/`: `validate_invitation`, `revoke_invitation`
- **Import or configuration changes:** both `urls.py` files; two management commands; `companies/services.py` (provisioning); `memberships/services/members.py`; `company_modules/services.py`; four authorization test files, `invitations/tests.py` and `notifications/test_core_events.py`.
- **Dependencies:** Phase 3, so that the extracted callers are updated once. Write the expired-invitation tests first.
- **Risks:** raising the "expired" error inside the transaction would lose the saved status; patching `send_invitation_email` in the wrong module would leave the real function running in tests; `catalog.py` must stay free of model imports.
- **Validation commands:** V4 for `apps.authorization apps.invitations apps.companies apps.memberships apps.notifications`; `$PY manage.py seed_core_permissions --help` and the same for both sync commands; then standard validation.
- **Acceptance criteria:** all 96 authorization and 19 invitations tests pass; an expired invitation is stored as expired; V7 shows exactly two fewer `select_for_update`.
- **Rollback:** standard. Use one pull request per module if the review becomes too large.
- **Status:** completed. All 96 authorization tests, 21 invitation tests, 178 related tests and 381 full-suite tests passed. Both expiration characterization tests passed before and after extraction. The route snapshot and standard checks passed, and the three identical token-lock query definitions became one. The changes remain unstaged. See [Phase 4 validation results](06-validation-and-acceptance-plan.md#phase-4-validation-results).

## Phase 5 – Plugin Manager and Company Modules

- **Objective:** separate module listing, lifecycle and queries. Plugin Manager needs no change and is only re-validated.
- **Affected modules:** company_modules; callers in billing and authorization.
- **File movements:** `views.py` → `controllers.py`; `services.py` → `services/catalog.py`, `services/lifecycle.py` and `repositories.py`.
- **Required extractions:** none beyond the split.
- **Import or configuration changes:** `urls.py`; `billing/services/{payments,webhooks}.py`; `authorization/controllers/permissions.py` reads `get_enabled_module_keys` from the repository; `test_services.py`, `test_plugin_access.py` and authorization's `test_module_permission_visibility.py`.
- **Dependencies:** Phase 4.
- **Risks:** this area has the most import cycles; `permissions.py` must keep its path for both plugins.
- **Validation commands:** V4 for `apps.company_modules apps.plugin_manager apps.billing apps.authorization`, then standard validation.
- **Acceptance criteria:** 115 company_modules and 8 plugin_manager tests pass; both plugins load without discovery errors.
- **Rollback:** standard.
- **Status:** completed. All 123 focused tests, 170 related tests and 381 full-suite tests passed after refactoring. The 63 HRMS tests remain in Company Modules. Both plugin registrations, the SDK contract and the route snapshot matched. See [Phase 5 validation results](06-validation-and-acceptance-plan.md#phase-5-validation-results).

## Phase 6 – Billing

- **Objective:** split the billing views and place business checks and the gateway in their layers, with no change to the payment flow.
- **Affected modules:** billing.
- **File movements:** `views.py` → four controllers; `gateways/` → `integrations/`.
- **Required extractions:** `require_billing_admin` → `permissions.py`; `validate_paid_module_checkout` → `services/pricing.py`.
- **Import or configuration changes:** `urls.py`; `services/payments.py`; three strings and one import in `test_payments.py`.
- **Dependencies:** Phase 5. Write the checkout validation tests first.
- **Risks:** the webhook view must keep `csrf_exempt`, its empty authentication and the raw body; the Razorpay call stays inside the transaction; the gateway logger name changes; `RenewSubscriptionView` and `CreatePaymentOrderView` handle configuration errors differently today, and this must not be "fixed" here.
- **Validation commands:** V4 for `apps.billing apps.company_modules apps.platform_admin apps.notifications`, then standard validation. Manually: one purchase and one duplicate webhook with Razorpay test keys.
- **Acceptance criteria:** 19 billing tests and the new ones pass; both URL prefixes serve the same routes; a duplicate webhook changes nothing.
- **Rollback:** standard. Deploy when no checkout is in progress, because the API restarts.
- **Status:** completed. The 24 Billing tests, 294 related tests and 386 full-suite tests passed. All 100 routes matched across both Billing mounts and the rest of the API. The duplicate webhook and checkout checks ran with mocked gateways and local signed fixtures. The manual Razorpay purchase remains unverified under the Phase 6 testing constraints. See [Phase 6 validation results](06-validation-and-acceptance-plan.md#phase-6-validation-results).

## Phase 7 – Notifications

- **Objective:** separate the feed from preferences; leave delivery untouched.
- **Affected modules:** notifications.
- **File movements:** `views.py` → `controllers/feed.py` and `controllers/preferences.py`; two test files → `tests/`.
- **Required extractions:** `PreferenceItemSerializer` → `serializers.py`; `preference_items` and `save_preferences` → `services.py`.
- **Import or configuration changes:** `urls.py`; relative imports in both test files.
- **Dependencies:** Phases 3 and 4.
- **Risks:** `feed_for` sets `request.feed_company_id` as a side effect, which the ticket and push code use, so it moves unchanged; the logger of `views.py` changes its name.
- **Validation commands:** V4 for `apps.notifications`, then standard validation. Manually: two browsers and two companies.
- **Acceptance criteria:** 30 tests pass; `realtime.py`, `consumers.py`, `tasks.py`, `events.py` and `core_events.py` show no diff.
- **Rollback:** standard.
- **Status:** completed. All 32 focused tests, 317 related tests and 388 full-suite tests passed. The two new callback tests passed before and after extraction. The API, ASGI, event catalog, Celery and Beat snapshots matched. Browser validation with live services remains outside the automated results. See [Phase 7 validation results](06-validation-and-acceptance-plan.md#phase-7-validation-results).

## Phase 8 – HRMS

- **Objective:** apply the same layers inside the plugin.
- **Affected modules:** HRMS plugin; nine test files in company_modules.
- **File movements:** `views.py` → six controllers; `services.py` → five service modules; `serializers.py` → four modules; nine test files → plugin `tests/` (D3).
- **Required extractions:**
  - `repositories.py`: `attendance_records_for`, `leave_balances_for`, `leave_requests_for`, `employees_with_relations`, `load_leave_request`
  - `services/leave.py`: `ensure_leave_balances`
  - `services/dashboard.py`: `dashboard_team_sections`
  - `HRMSHomeView` from `urls.py`
- **Import or configuration changes:** `urls.py`, `tasks.py`, `notifications.py`; `from . import notifications` becomes `from .. import notifications` in service modules; one patch string; the standard test command (D3).
- **Dependencies:** Phases 3 to 7, because HRMS uses their stable paths. Do it in this order: services, serializers, repositories, controllers, tests.
- **Risks:** route order for `cancel/`; team scope in the new repository functions; task names; 63 tests silently skipped by the old command; `ensure_leave_balances` must run before the QuerySet is evaluated.
- **Validation commands:** `$PY manage.py test apps pulse_plugin_hrms --noinput`, then standard validation.
- **Acceptance criteria:** 63 HRMS tests found and passing in their new place; total unchanged; `plugin.py`, `apps.py`, `models.py`, migrations and templates show no diff; automatic check-out works through a real worker and Beat.
- **Rollback:** standard. The test move is a separate commit and can be reverted alone.
- **D3 outcome:** discovery from `backend/` without labels skipped the probe under the plugin source path. The 63 original tests stay under Company Modules, and the full test command stays `manage.py test --noinput`. See [Phase 8 validation results](06-validation-and-acceptance-plan.md#phase-8-validation-results).
- **Status:** completed and approved. All 65 focused tests, 278 related tests and 390 full-suite tests passed with zero skips. Both plugins and all contract snapshots matched. An isolated Celery Beat and worker run closed an attendance record at company-local midnight over the in-memory broker.

## Phase 9 – Platform Admin and Common

- **Objective:** organise platform administration and settle the unused app.
- **Affected modules:** platform_admin, common.
- **File movements:** `views.py` → three controllers.
- **Required extractions:** `set_company_status` → `services.py`; `get_platform_admin_companies_queryset` and `companies_with_module_installed` → `repositories.py`.
- **Import or configuration changes:** `urls.py`. `apps/common` is kept (D4 deferred).
- **Dependencies:** Phases 5 and 6.
- **Risks:** `permissions.py` must keep its path; the 400 messages of suspend and activate stay in the controller.
- **Validation commands:** V4 for `apps.platform_admin`, then standard validation.
- **Acceptance criteria:** 28 tests pass; snapshot identical.
- **Rollback:** standard. Each removal is its own commit.
- **Status:** completed and approved. All 33 focused tests, 341 related tests and 395 full-suite tests passed with zero skips. Five characterization tests passed before and after extraction. Common remains registered with its original files, and the contract snapshots match. See [Phase 9 validation results](06-validation-and-acceptance-plan.md#phase-9-validation-results).

## Phase 10 – Frontend

- **Objective:** group the frontend by feature without changing what is rendered.
- **Affected modules:** `frontend/src`.
- **File movements:** 91 files, in five working-tree batches: `shared`; contexts with `auth`, `authorization` and `notifications`; `companies`, `members`, `modules`, `billing` and `dashboard`; `hrms` and `platform-admin`; `app`.
- **Required extractions:** none.
- **Import or configuration changes:** relative import paths only. `main.tsx` keeps its place, so `index.html` does not change. The unused frontend files are not removed (D5 deferred).
- **Dependencies:** none on backend phases. It can run earlier if that suits the team.
- **Risks:** CSS order; a duplicated `axios.ts` or context; filename case on Linux.
- **Validation commands:** V8 after every batch. Browser smoke checks run against the baseline and final builds.
- **Acceptance criteria:** CSS hash equals the baseline; type check and build pass; no new lint warnings; empty old folders are gone.
- **Rollback:** standard.

- **Status:** completed and approved. All 91 mapped files moved in five unstaged batches. TypeScript, lint parity, production output parity and the 395-test backend regression passed. See the [Phase 10 completion report](07-phase-10-frontend-completion.md).

## Phase 11 – Final regression validation

- **Objective:** prove that behaviour is unchanged and the architecture rules hold.
- **Affected modules:** all.
- **File movements, extractions, import changes:** none.
- **Dependencies:** Phases 1 to 10.
- **Risks:** differences that only appear with real Redis, worker, Beat and browser.
- **Validation commands:** V1 to V8, the architectural searches, the security checks and the full regression checklist in [06](06-validation-and-acceptance-plan.md).
- **Acceptance criteria:** all final criteria in [06, section 8](06-validation-and-acceptance-plan.md#8-final-acceptance-criteria).
- **Rollback:** revert the phase that introduced the problem; later phases that touch the same files must be reverted first.

- **Status:** complete. Architectural progress is 11 of 11 phases. The final verification and its integration limits are recorded in [Phase 11 final verification](08-final-architecture-verification.md). Final acceptance and the Git checkpoint await approval.
