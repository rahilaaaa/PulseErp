# 01 – Current Architecture Audit

This document preserves the original audit. The current defect and readiness assessment is in [Phase 11 final verification](08-final-architecture-verification.md).

State of branch `feat/real-time` at commit `ab0d5b5`, audited 16 December 2026. The working tree was clean. No source file was changed.

## 1. Summary

Pulse is already a modular monolith: one Django app per business area, plugins loaded through entry points, and a separate React client. Most business rules are already in service functions. The refactoring is therefore mainly renaming and splitting, not redesign.

| Finding | Where |
|---|---|
| Already well organised | plugin_manager, SDK, accounts services, billing services, notification delivery |
| Business logic inside views | company setup, member update, invitation validate and revoke, billing checkout check, company suspension, HRMS dashboard and leave balances |
| Files with several responsibilities | `invitations/services.py` (766 lines), HRMS `views.py` (630), `authorization/services.py` (585), HRMS `services.py` (498), `billing/views.py` (485), `company_modules/services.py` (431) |
| Repeated queries | role with permissions (3×), locked invitation by token (3×), membership lookup (2×), HRMS employee list (2×) |
| Naming differs between modules | `views/` package, `views.py`, `selection_views.py`, `management_views.py`, `gateways/` |
| Hidden test gap | 96 authorization tests never ran by default, and 5 of them failed. Both fixed in Phase 1 |

## 2. Overall structure

| Part | Technology | Role |
|---|---|---|
| `backend/` | Django 5.2, DRF, SimpleJWT, Celery with Redis, Channels with Daphne, PostgreSQL | API, background jobs, WebSocket |
| `frontend/` | React 19, TypeScript, Vite, axios | Company workspace and Platform Admin client |
| `plugins/` | Python packages with the entry-point group `pulse.plugins` | HRMS (complete), Project Management (manifest and one endpoint) |
| `packages/` | `pulse-plugin-sdk` | Plugin contract: `PluginManifest`, `PluginPermission` |

**Request path:** JWT authentication → `HasActiveCompany` sets `request.company` and `request.company_membership` from the token → permission class → view → serializer, service or ORM.

**Start-up path:** `settings.py` calls `load_plugin_configuration()`, which discovers and validates plugins, adds their Django apps and provides their URL modules to `config/urls.py`. This happens before Django's app registry is ready.

**Event path:** business code → `notifications.core_events` or the HRMS `notifications.py` → `notify()` → database row → after commit: WebSocket push and email task.

## 3. Backend modules

Endpoint counts come from the live URL configuration: 100 API routes in total, with the nine billing routes mounted twice.

### accounts – 10 endpoints, 31 tests

| Topic | Current state |
|---|---|
| Controllers | `views/` package, one file per endpoint group. `views.py` is a stub hidden by the package |
| Business logic | `services/`: registration, email verification, password reset, Google account linking, cookies |
| Queries | Simple ORM calls; `select_for_update` on verification and reset tokens |
| Serializers | `serializers/`, except two password reset serializers defined in `views/password_reset.py` |
| Auth and permissions | Public endpoints; `csrf_protect` on login, Google login, logout and refresh; refresh token in a cookie |
| Integrations | Google token verification, SMTP |
| Background tasks, WebSocket | None. Emails are sent after commit in the request |
| Cross-module | `serializers/token_refresh.py` reads `memberships.models` |
| Transactions | `register_user`, token verification and reset are atomic; Google login opens the transaction in the view |
| Patch paths | `services.google_auth.id_token…`, `views.google_login.verify_google_credential` |

Problems: the login response is built in three places (login, Google login, invitation acceptance); company token creation is duplicated in `token_refresh.py` and `memberships/services.py`.

### companies – 4 endpoints, no tests

| Topic | Current state |
|---|---|
| Controllers | `views.py`, 4 views |
| Business logic | `services.py` completes onboarding. Company setup is inline in `CompanyOnboardingSetupView`: locks the user, creates company and owner membership, provisions roles |
| Queries | Simple ORM calls |
| Serializers | `company.py`, `onboarding.py` (`validate_industry` is defined twice; the second definition wins) |
| Auth and permissions | `HasActiveCompany`; `CanManageCompany` for updates |
| Integrations, tasks, WebSocket | None directly; emits a "company registered" event |
| Cross-module | authorization provisioning, memberships, notifications |
| Transactions | Setup in the view; completion in the service |

Problem: the most important workflow has no tests and its logic is in the view.

### memberships – 5 endpoints, 25 tests

| Topic | Current state |
|---|---|
| Controllers | `views.py`, `selection_views.py`, `management_views.py` |
| Business logic | `services.py` issues the company token. Member update is inline in `perform_update`: lock, self-edit guard, protected-role guard, role replacement, events |
| Queries | `company_member_queryset`; the same membership lookup in `HasActiveCompany` and `ActiveCompanyView` |
| Serializers | Three files at the app root |
| Auth and permissions | `permissions/company_access.py` (`HasActiveCompany`, the tenant gate of the whole system), `company_management.py` |
| Integrations, tasks, WebSocket | Events only |
| Cross-module | authorization (access, services), notifications |
| Transactions | `perform_update` is atomic with a row lock |

Problem: `permissions/__init__.py` holds an older, unused copy of `HasActiveCompany` without the suspended-member response.

### authorization – 4 endpoints, 96 tests (not run by default before Phase 1)

| Topic | Current state |
|---|---|
| Controllers | `views.py`, 4 views |
| Business logic | `services.py`: permission registration, role management, membership roles. `provisioning.py`: system roles. `access.py`: effective permissions |
| Queries | Role with permissions three times; permission catalog filtered by enabled modules |
| Serializers | `serializers.py`; the create serializer saves the role |
| Auth and permissions | `permissions.py`; `catalog.py` is pure data, read while settings load |
| Integrations, tasks, WebSocket | Role changes push a permission refresh through notifications |
| Cross-module | invitations, memberships, company_modules, SDK |
| Transactions | Every service is atomic with locks; role views are atomic too |
| Dynamic imports | Three management commands; a test imports a migration by path |

Problems: `tests/` has no `__init__.py`. The system role definitions exist in `provisioning.py` and again in `sync_system_role_permissions.py`. `catalog.py` has legacy constants without users.

### invitations – 6 endpoints, 19 tests

| Topic | Current state |
|---|---|
| Controllers | `views.py`, 6 views; validate and revoke contain locking and status changes |
| Business logic | `services.py`: tokens, create, resend, accept, register and accept |
| Queries | The same locked lookup by token hash three times |
| Serializers | `serializers.py`, including role validation queries |
| Auth and permissions | `CanManageInvitations`; public validate and accept-new-user endpoints |
| Integrations | `send_invitation_email`, about 190 lines with inline HTML, inside the service file |
| Cross-module | accounts (cookies), authorization, companies, memberships, notifications |
| Transactions | Atomic with locks. Expired status is committed before the error is returned |
| Patch paths | `views.send_invitation_email` (create), `services.send_invitation_email` (resend) |

### plugin_manager – no endpoints, 8 tests

Discovery, validation, registry, bootstrap and catalog synchronisation are separate single-purpose files. `services.py` uses a lazy import of `company_modules.models`. Well organised; no change proposed.

### company_modules – 6 endpoints, 115 tests (63 of them test HRMS)

| Topic | Current state |
|---|---|
| Controllers | `views.py`, 6 thin views |
| Business logic | `services.py`: listing, install, uninstall, enable, disable |
| Queries | Installation queries in the same file |
| Serializers | `serializers.py` |
| Auth and permissions | `HasInstalledModule` checks installation, availability and entitlement; used by both plugins |
| Integrations, tasks, WebSocket | Events only |
| Cross-module | authorization, billing, plugin_manager, memberships, notifications |
| Transactions | Every lifecycle function is atomic with locks on catalog and installation |

### billing – 9 endpoints, mounted twice, 19 tests

| Topic | Current state |
|---|---|
| Controllers | `views.py`, 485 lines, 9 views for administrators, companies and Razorpay |
| Business logic | `services/` is well divided. Two helper functions in `views.py` hold an access rule and the checkout validation |
| Queries | In services; locks on subscriptions and payments |
| Serializers | `serializers.py`; the subscription list is built by hand in the view |
| Auth and permissions | Platform Admin, or company owner and admin by membership role. The webhook is public and checks a signature |
| Integrations | `gateways/razorpay.py` |
| Background tasks | `expire_subscriptions` management command |
| Cross-module | company_modules (activates purchases), plugin_manager, platform_admin permissions, notifications |
| Transactions | The order is created at Razorpay inside the transaction; webhook events are deduplicated with a savepoint |
| Patch paths | `services.payments.RazorpayGateway`, `gateways.razorpay.razorpay.Client`, two logger names |

### notifications – 7 endpoints, 30 tests

| Topic | Current state |
|---|---|
| Controllers | `views.py`; also contains the feed scoping, preference rules and one serializer |
| Business logic | `services.py` (`notify`, recipients, read state), `events.py` (registry), `core_events.py` (domain events) |
| Queries | `feed_for` limits the feed to the active company or the platform scope |
| Background tasks | `send_notification_email` |
| WebSocket | `consumers.py`, `realtime.py`; route `ws/notifications/`; signed 30-second ticket |
| Cross-module | memberships, authorization, platform_admin permissions |
| Transactions | Push and email only after commit |
| Patch paths | `services._after_commit` |

### platform_admin – 8 endpoints, plus the billing routes, 28 tests

| Topic | Current state |
|---|---|
| Controllers | `views.py`, 8 views; suspend and activate are inline |
| Business logic | `services.py`: overview, modules, company query |
| Queries | Cross-tenant by design |
| Serializers | `serializers.py`; subscription data causes one query per row |
| Auth and permissions | `IsPlatformAdmin`, also used by billing and notifications |
| Integrations, tasks, WebSocket | Company status event |
| Transactions | Status change and module availability |

### common – no endpoints, no tests

Only stubs: no models, migrations, URLs or importers.

### config

`settings.py` (plugins, Celery, Channels, JWT, Beat schedule), `urls.py`, `asgi.py` (HTTP and WebSocket), `celery.py`. No change is needed; `common` is kept (decision D4 deferred).

## 4. Plugins and packages

### HRMS – 31 endpoints, 63 tests (stored in `company_modules/tests`)

| Topic | Current state |
|---|---|
| Controllers | `views.py`, 630 lines: employees, departments, designations, attendance, leave, holidays, dashboard. `HRMSHomeView` is in `urls.py` |
| Business logic | `services.py`, 498 lines: scope, employees, attendance, leave, balances |
| Queries | Scope helpers in views and services; dashboard totals inline in the view |
| Serializers | `serializers.py`; employee writes call services |
| Auth and permissions | `HasHRMSPermission` combines active company, installed module and permission |
| Background tasks | Leave emails and automatic check-out (Beat, every five minutes) |
| WebSocket | Through core notifications |
| Transactions | Services are atomic with locks; holiday views are atomic |
| Dynamic references | Entry point `pulse_plugin_hrms.plugin:plugin`; manifest strings for app config and URLs; Beat task name |
| Cross-module | Only stable core paths: access, catalog, `HasInstalledModule`, `HasActiveCompany`, membership and user models, notification services |

Problems: `LeaveBalanceListView` writes to the database during a GET request, inside `get_queryset`. Tests of the plugin are stored in the core.

### Project Management – 1 endpoint

Manifest and a home endpoint protected by the core permission classes. Minimal and correct.

### SDK

`contracts.py` has no Django or application dependency. No problem found.

## 5. Frontend

| Folder | Content |
|---|---|
| `api/` | One file per backend area; `axios.ts` holds the access token, refresh and suspension handling |
| `types/` | One file per area |
| `contexts/` | Auth, Permission, Notification |
| `layouts/`, `routes/` | Four layouts, four route guards |
| `pages/` | 20 workspace pages, 9 HRMS files, 5 Platform Admin pages |
| `components/`, `utils/` | Shared and feature-specific code mixed |

- Code is grouped by technical type, so one feature is spread over five or six folders.
- All CSS is global; the order of imports decides which rule wins.
- Features communicate through four window events. `pulse:membership-suspended` is sent but nothing listens to it.
- Very large pages: Platform Admin `ModulesPage` (1,178 lines), `ModulesPage` (1,129, including Razorpay checkout), `UsersPage` (982), `RolesPage` (862).
- `DashboardPage` embeds `HrmsDashboardPage`.
- There are no frontend tests.

## 6. Already well organised – keep

`plugin_manager/`, `billing/services/`, `accounts/services/`, `accounts/serializers/`, `authorization/access.py` and `catalog.py`, `company_modules/permissions.py`, `memberships/permissions/company_access.py`, notification `events.py`, `core_events.py`, `realtime.py`, `consumers.py` and both `tasks.py`, all models and migrations, the SDK, and the Project Management plugin.

## 7. Problems identified, not fixed

Architectural problems are addressed by the plan. The items below are the defect register: existing defects or weaknesses that are recorded but not fixed during refactoring (decision D6). P1 and P2 were test-discovery problems and are resolved.

| # | Observation | Location |
|---|---|---|
| P1 | 96 tests are not discovered. **Resolved in Phase 1** (`__init__.py` added) | `authorization/tests/` |
| P2 | Five of them failed because the fixture did not seed core permissions. **Resolved in Phase 1** (fixture only) | `test_module_permission_visibility.py` |
| P3 | Expired subscriptions are processed only by a manual command; it is not in the Beat schedule | `billing/management/commands/expire_subscriptions.py` |
| P4 | `RenewSubscriptionView` does not handle missing gateway configuration as `CreatePaymentOrderView` does | `billing/controllers/subscriptions.py` and `billing/controllers/payments.py` |
| P5 | Razorpay is called while database locks are held | `billing/services/payments.py` |
| P6 | Some notification events require permissions that are not seeded, so only owners receive them and other users cannot see those preferences | `notifications/events.py`, `seed_core_permissions.py` |
| P7 | A leave year starting on 29 February would raise an error in other years; the dashboard function guards against it | HRMS `leave_year_for` |
| P8 | The balance check in `decide_leave_request` compares in an unusual way and should be reviewed | HRMS `services.py` |
| P9 | One query per row in two lists | `platform_admin/serializers.py`, billing subscription list |
| P10 | `google-auth` is imported but missing from `requirements.txt`, which is also UTF-16 encoded | `backend/requirements.txt` |
| P11 | `DEBUG` is fixed to `True` and cookies are not marked secure | `config/settings.py` |
| P12 | Generated files are committed | `__pycache__`, `celerybeat-schedule`, `*.egg-info` |
| P13 | Email templates are not declared as package data | `plugins/hrms/pyproject.toml` |
| P14 | The client type for onboarding steps lacks `workspace_setup`, which the API returns | `frontend/src/types/onboarding.ts` |
| P15 | Unused code and files (removal deferred by D5) | [03, section 13](03-file-migration-mapping.md#13-verified-unused-files-removal-deferred) |
| P16 | A signed capture webhook can return HTTP 400 after module installation fails while leaving the subscription active and its payment pending. Confirmed against the pre-Phase-6 code with a local signed fixture and mocked installation failure. Remediation requires separate approval under D6. | `billing/services/webhooks.py` (`_activate_paid_payment`, `process_webhook_event`) |

P10 can break a fresh installation, and P11 matters before any production deployment.

## 8. Baseline validation results

The test runs used the separate database `test_pulse_plan_baseline`, which Django removed afterwards. Failures were not fixed.

| Check | Result |
|---|---|
| `git status` before the audit | Clean |
| `manage.py check` | Pass, no issues (before and after Phase 1) |
| `manage.py makemigrations --check --dry-run` | Pass, no changes detected |
| `manage.py test`, before Phase 1 | Pass: 275 of 275, 603 seconds (the 96 authorization tests were not discovered) |
| `manage.py test`, after Phase 1 | **Pass: 378 of 378**, 549 seconds, exit 0 |
| Ten authorization test files, run by explicit name, before Phase 1 | 91 of 96 pass; 4 failures and 1 error (P2) |
| Same, after Phase 1 | **96 of 96 pass** |
| Contract snapshot | 100 routes, 5 application tasks, 1 Beat entry, both plugins loaded, no discovery errors |
| Isolated import of every backend module | Pass, 149 modules |
| `manage.py check --deploy` | 5 warnings (P11 and HTTPS settings) |
| TypeScript (`tsc`) | Pass |
| `vite build`, output outside the repository | Pass; one warning about a JavaScript file over 500 kB |
| Built CSS | 126.76 kB, SHA-256 `00edf7ce068cd86310b62907e47be715ae1610b1eaa0a461c3d877c6b1396356` |
| `oxlint` | Exit 0, 33 warnings, no errors (after Phase 1) |

**Not checked:** a running Celery worker and Beat, Redis, WebSocket in a browser, real Razorpay, Google and SMTP calls, and the visual appearance of the client. There is no frontend test suite. These are part of the manual checklist in [06](06-validation-and-acceptance-plan.md#5-regression-checklist).
