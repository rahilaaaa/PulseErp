# 04 – Dependency and Risk Analysis

The final transaction, dependency and integration evidence is in [Phase 11 final verification](08-final-architecture-verification.md).

Check names such as **V3** refer to the commands in [06](06-validation-and-acceptance-plan.md#2-standard-checks).

## Summary

| # | Area | Risk | Level | Main mitigation |
|---|---|---|---|---|
| 1 | Circular imports | A moved import closes a cycle | High | Keep lazy imports lazy; repositories import only models |
| 2 | Historical migrations | An old migration cannot import its dependency | Low | `accounts/models.py` does not move |
| 3 | App labels | Tables and migrations detach from the app | Low | `apps.py` and labels do not change |
| 4 | URL registration | Endpoint, name or order changes | High | Compare a route snapshot |
| 5 | Plugin entry points | Plugin no longer loads | Medium | `plugin.py`, `apps.py`, `urls.py` do not move |
| 6 | Package discovery | A new folder is not importable, or tests vanish | High | `__init__.py` in every package; compare test counts |
| 7 | Celery task names | Queued or scheduled tasks become unknown | High | `tasks.py` files do not move |
| 8 | Beat schedule | Automatic check-out stops | High | Same; compare the schedule |
| 9 | WebSocket routing | Live notifications stop | Medium | `consumers.py` and `realtime.py` do not move |
| 10 | Transaction boundaries | Partial writes, lost state, early emails | High | Extract whole blocks |
| 11 | Locks and QuerySet evaluation | Race conditions return | High | `lock_` functions return evaluated rows |
| 12 | Tenant-scoped queries | Data of another company becomes visible | High | `company` is a required argument |
| 13 | Permission enforcement | A check is dropped or reordered | High | Compare permission classes per view |
| 14 | Frontend imports | Broken or duplicated modules | Medium | Type check and build |
| 15 | React providers | Lost session, permission or socket state | Medium | `main.tsx` tree and provider keys do not change |
| 16 | CSS order | Visual changes | High | CSS bundle must be byte-identical |
| 17 | Test patch paths | Tests fail, or pass without testing | High | Patch where the name is looked up |

## 1. Circular imports

Service-level dependencies between modules today:

```text
authorization.views ──────► company_modules.services ──► authorization.services
company_modules.services ─► billing.services.entitlements ──► company_modules.models
billing.services.payments / webhooks ──► company_modules.services
authorization.services ───► invitations.models, memberships.models
companies, memberships, invitations, company_modules, platform_admin
                       └──► notifications.core_events ──► notifications.services
notifications.views ──────► platform_admin.permissions, authorization.access
billing.views ────────────► platform_admin.permissions
```

These imports are lazy today and must stay inside their functions:

| File | Lazy import |
|---|---|
| `plugin_manager/services.py` | `company_modules.models` |
| `notifications/services.py` | `.realtime`, `.tasks` |
| `notifications/core_events.py` | `memberships.models`, `plugin_manager.models` |
| `billing/services/notifications.py`, `billing/services/webhooks.py` | `notifications.core_events` |
| `billing/services/subscriptions.py` | `company_modules.models` |
| HRMS `notifications.py` | `.tasks` |
| HRMS `tasks.py` | `.services`, `accounts.models` |
| HRMS `serializers.py` (`EmployeeWriteSerializer`) | `memberships.models` |
| HRMS `views.py` (`_current_leave_year`) | `.services`; may become a normal import because the module already imports services |

The plan removes one edge: `authorization.controllers.permissions` will read `get_enabled_module_keys` from `company_modules.repositories`, which imports only models.

Phase 5 applied that import change. Billing payments and webhooks now point to `company_modules.services.lifecycle`. Lifecycle and catalog both use `billing.services.entitlements`, whose Company Modules dependency remains limited to `company_modules.models`. Plugin Manager still imports that model lazily during catalog synchronization.

A new edge is `companies.services` → `authorization.services.provisioning`. It is safe because nothing in `authorization` imports `companies.services`.

- **Mitigation:** split files along existing function boundaries; do not turn lazy imports into top-level imports; keep repositories limited to models.
- **Validation:** V1 (system check) after every file move; V6 (import every module on its own).

## 2. Historical migration imports

`accounts/migrations/0001_initial.py` is the only migration that imports application code (`apps.accounts.models.UserManager`). `authorization/tests/test_hrms_permissions.py` imports migration `0004_normalize_hrms_permissions` by path.

- **Mitigation:** no `models.py` or migration is moved, renamed or edited.
- **Validation:** V2 must report "No changes detected". The test run creates its database by running every migration.

## 3. App labels

Labels come from the last part of each `AppConfig.name`; the plugin label is `pulse_plugin_hrms`. Table names, migration history, content types and string foreign keys depend on them.

- **Mitigation:** no `apps.py`, label or `INSTALLED_APPS` path changes. `common` is kept (D4 deferred). It has no models, migrations or foreign keys, so keeping it has no cost.
- **Validation:** V2, and the label list in the V5 snapshot.

## 4. URL registration

- There are 100 API routes. `billing.urls` is included twice (`/api/billing/` and `/api/platform-admin/billing/`), under two namespaces.
- In the HRMS plugin `leave/requests/<pk>/cancel/` must stay before `leave/requests/<pk>/<str:action>/`. Otherwise cancel requests reach `LeaveDecisionView` and return 404.
- In platform_admin, `companies/<pk>/<str:action>/` is also a catch-all.
- **Mitigation:** edit only the import lines of each `urls.py`, never the `urlpatterns` list.
- **Validation:** V5. Route, name and view class name must match the baseline line by line, including order.

## 5. Plugin entry points

`pyproject.toml` declares `pulse_plugin_hrms.plugin:plugin`. The manifest names `pulse_plugin_hrms.apps.HRMSConfig` and `pulse_plugin_hrms.urls`. Discovery runs **while settings load**, before Django's app registry is ready, and imports `apps.authorization.catalog`.

- **Mitigation:** `plugin.py`, `apps.py`, `urls.py`, `catalog.py` and the early-loaded `plugin_manager` files stay unchanged or keep their path. The plugin's `__init__.py` stays empty. `authorization/__init__.py` stays empty.
- **Validation:** V5 must list both plugins and no discovery errors. A discovery error does not necessarily stop the server, so an empty error list is an explicit check.

## 6. Package discovery

- New folders without `__init__.py` can still be imported as namespace packages, but test discovery skips them. This has already happened: `authorization/tests/` has no `__init__.py`, and its 96 tests are not part of the default run. Five of them failed today without anyone being told. Phase 1 made all 96 run and fixed the five.
- `module.py` and `module/` cannot coexist: Python silently prefers the package.
- A plain `manage.py test` from `backend/` searches only `backend/`. A probe with a temporary package confirmed that tests inside a plugin are found only when the package is named: `manage.py test apps pulse_plugin_hrms`. If D3 is approved and the old command is used, 63 tests disappear without an error.
- The HRMS `pyproject.toml` declares no package data, so email templates could be missing from a non-editable wheel. This exists today and the plan does not change it.
- **Mitigation:** remove the old file in the same commit that creates the package; update the documented test command in the same phase as D3 (Phase 8).
- **Phase 8 decision:** retain the nine HRMS test modules under Company Modules. The Phase 8 probe found zero copies under plain discovery and one under explicitly labeled discovery. The plain full-suite command remains the validation entry point.
- **Validation:** V3, comparing the number of tests with the expected total in [06](06-validation-and-acceptance-plan.md#3-expected-test-counts).

## 7. Celery task names and autodiscovery

Names derive from module paths:

```text
apps.notifications.tasks.send_notification_email
pulse_plugin_hrms.tasks.auto_checkout_open_sessions
pulse_plugin_hrms.tasks.notify_leave_submitted
pulse_plugin_hrms.tasks.notify_leave_decided
pulse_plugin_hrms.tasks.send_leave_email
```

`autodiscover_tasks()` looks only for a module named `tasks` in each installed app. Renaming would also strand messages already queued in Redis.

- **Mitigation:** neither `tasks.py` is moved or split.
- **Validation:** V5 task list. Restart the worker after deployment so that it loads the new service paths.

## 8. Beat schedule

Settings contain one entry, `hrms-auto-checkout-open-sessions`, every five minutes, pointing to the HRMS task by name.

- **Mitigation:** no change to the entry or the task. `expire_subscriptions` is a management command that is not scheduled today; that is recorded for follow-up, not changed.
- **Validation:** V5 schedule list, and the auto check-out tests.

## 9. WebSocket routing

`config/asgi.py` imports `apps.notifications.consumers.NotificationConsumer` and serves `ws/notifications/`. Access uses a signed 30-second ticket. Group names are built in `realtime.py`.

- **Mitigation:** `consumers.py`, `realtime.py` and `config/asgi.py` stay unchanged. `WebSocketTicketView` moves together with `feed_for`.
- **Validation:** the existing WebSocket tests, which run the real ASGI application, and a manual browser check with two companies.

## 10. Transaction boundaries

| Flow | Behaviour that must survive |
|---|---|
| Company setup | Company, owner membership and system roles are all created or none are |
| Member update | Lock, guards, role replacement, status and events share one transaction |
| Invitation validate, revoke, accept | "Expired" is **saved and committed**, and the error is returned afterwards. Raising inside the block would roll the status back |
| Invitation create | Nested atomic block for the duplicate check; email in `on_commit` from the controller |
| Payment order | Razorpay is called inside the transaction today; leave it there |
| Webhook | Outer transaction plus an inner savepoint that detects duplicate events through `IntegrityError` |
| Module install | Installation, permission registration and event share one transaction |
| Leave and attendance | Each service function is atomic; emails and notifications are queued after commit |
| Platform suspend or activate | Status and event share one transaction |

- **Mitigation:** move complete functions with their decorators. When extracting from a view, move the whole `with transaction.atomic()` block, never part of it. Repositories open no transactions.
- **Validation:** V7 counts the transaction and lock statements before and after. Existing invitation, webhook and leave tests; the new characterization tests (see [06, section 4](06-validation-and-acceptance-plan.md#4-gaps-to-close-before-moving-risky-code)).

Phase 3 compared the original and extracted lock, guard, write and event statements in order. Company setup exits the atomic block normally before translating a conflict into HTTP 409. The provisioning failure test verified that the company, membership and roles are absent after rollback. Membership management keeps role replacement, the serializer save and both notification calls under the same atomic decorator.

Phase 4 compared the validation, revocation and acceptance statements with the original code. Validation and revocation still persist expiration before the API returns HTTP 400. The shared token query keeps `select_for_update`, the company join and immediate `.first()` evaluation at the original lookup point in each caller's transaction. Revocation retains its separate company-scoped lock. The create and resend email callbacks remain at their original commit boundaries.

Phase 6 compared the Billing controller classes and both extracted helpers with the original syntax. Payment and webhook services retained their lock and savepoint order, Decimal calculations, signature checks and notification calls. The webhook controller retains the raw request body check before JSON parsing, the CSRF exemption and empty authentication list. The existing failed-installation outcome is recorded as P16 in the [defect register](01-current-architecture-audit.md#7-problems-identified-not-fixed).

Phase 7 compared every pre-existing notification service definition and confirmed the same bulk creation, deduplication, recipient filtering and commit callback. Both characterization tests exercised callback registration with mocked delivery. They cover push-before-email order when the callback runs and callback suppression after rollback. The feed's synchronous read-state push stays in the controller at its original call sites. ASGI, the channel consumer, event catalog and task implementation retain their source and paths.

## 11. Locking and QuerySet evaluation

`select_for_update()` takes the lock only when the QuerySet is evaluated, and only inside a transaction. A repository that returns an unevaluated QuerySet could lock too late or not at all.

- **Mitigation:** `lock_invitation_by_token_hash` ends with `.first()`, like the code it replaces. All other locks stay inside their service functions. Lock order (for example balance before request) is not changed because functions move whole.
- Views that write inside `get_queryset` (leave balances) return a lazy QuerySet that is evaluated after the writes. `ensure_leave_balances` must run before the QuerySet is evaluated, as today.
- **Validation:** V7; the leave concurrency and webhook tests, which use real transactions; a PostgreSQL database, because other databases ignore these locks.

## 12. Tenant-scoped queries

`HasActiveCompany` sets `request.company` from the token. Every tenant query filters on it. `notifications.feed_for` and the HRMS scope functions add stricter rules.

- **Mitigation:** repository functions take `company` as a required argument. HRMS functions also take the already-authorized employees. Cross-tenant queries exist only in `platform_admin` and have explicit names. `lock_invitation_by_token_hash` is the one lookup without a company, because the secret token identifies the invitation.
- **Validation:** existing cross-company tests; a review of every repository function for a company filter (S2 in [06](06-validation-and-acceptance-plan.md#6-security-checks)).

## 13. Permission enforcement

- Some views build permissions in `get_permissions`, some use `permission_map`, and some check inside the method (`require_billing_admin`, preferences). The order decides whether a caller sees 401, 403 or 404.
- `HRMSDashboardView` uses other permission classes than the rest of HRMS.
- The unused `HasActiveCompany` in `memberships/permissions/__init__.py` lacks the suspended-member response and stays under D5. Phase 3 verified that all callers and plugins use `memberships.permissions.company_access.HasActiveCompany`.
- **Mitigation:** class attributes and methods move unchanged; the two shared checks stay at the same point in each method.
- **Validation:** V5 includes permission classes per view; existing 401, 403 and 404 tests.

## 14. Frontend imports

The approved mapping moved 91 files and changed the associated relative imports.

- **Mitigation:** move one feature at a time, using `git mv` and specifier edits only. No aliases or barrel files. Windows ignores filename case but Linux builds do not, so keep the exact case.
- `shared/api/axios.ts` must exist once. Two copies would hold two access tokens and two refresh requests.
- **Validation:** V8 (type check, lint, build) after each feature; a search for imports of the old folders.

## 15. React providers and contexts

Order today: `StrictMode` > `BrowserRouter` > `GoogleOAuthProvider` > `AuthProvider` > `PermissionProvider` > `App`. `NotificationProvider` is mounted inside the two layouts, with a `key` that resets it when the company changes.

These window events connect features without imports: `pulse:auth-expired`, `pulse:permissions-changed`, `company-modules-updated` and `pulse:membership-suspended` (sent, but no listener exists today).

- **Mitigation:** `main.tsx` and both layouts change only their import paths. Event names and the session storage key `pulse_active_company_id` do not change.
- **Validation:** manual checks for login, refresh, company switch, role change and module install.

## 16. CSS import ordering

All CSS is global, so a later rule wins. The order in the built bundle today is:

```text
Notifications → PlatformAdminLayout → OnboardingLayout → hrms/EmployeesPage → RolesPage
→ BillingPage → PlatformAdminPages → platform-admin/BillingPage → HrmsLayout
→ App → index → theme
```

- **Mitigation:** keep the order of import statements in `main.tsx`, `App.tsx` and every page, even where another order would look tidier. Do not run an import sorter.
- **Validation:** V8 compares the SHA-256 hash of the built CSS with the baseline. Any difference fails the phase.

## 17. Test mocks and patch paths

| Today | After | Phase |
|---|---|---|
| `apps.accounts.services.google_auth.id_token.verify_oauth2_token` | `apps.accounts.integrations.google_auth.id_token.verify_oauth2_token` | 2 |
| `apps.accounts.views.google_login.verify_google_credential` | `apps.accounts.controllers.google_login.verify_google_credential` | 2 |
| `apps.invitations.views.send_invitation_email` | `apps.invitations.controllers.management.send_invitation_email` | 4 |
| `apps.invitations.services.send_invitation_email` | `apps.invitations.services.management.send_invitation_email` | 4 |
| `apps.billing.gateways.razorpay.razorpay.Client` | `apps.billing.integrations.razorpay.razorpay.Client` | 6 |
| `assertLogs("apps.billing.gateways.razorpay")` | `assertLogs("apps.billing.integrations.razorpay")` | 6 |
| `pulse_plugin_hrms.services.timezone.now` | `pulse_plugin_hrms.services.attendance.timezone.now` | 8 |

These stay valid: `apps.billing.services.payments.RazorpayGateway`, `apps.billing.services.webhooks.install_company_module`, `apps.notifications.services._after_commit`, `apps.plugin_manager.discovery.entry_points`, and both names in `sync_plugin_permissions`.

The mapping flagged `apps.billing.gateways.razorpay`, `apps.notifications.views` and `pulse_plugin_hrms.services` as logger names affected by moves. Phase 8 kept the original `pulse_plugin_hrms.services` logger name in the attendance service so automatic check-out failures continue to use the same category.

- **Mitigation:** change only strings and imports in tests, never assertions.
- **Validation:** V3, and a review of each test diff.
