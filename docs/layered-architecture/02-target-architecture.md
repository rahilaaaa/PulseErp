# 02 – Target Architecture

Phases 1–10 implemented and reviewed these layers. The realized structure and approved deviations are documented in [Phase 11 final verification](08-final-architecture-verification.md).

The Accounts layers were implemented in Phase 2, Companies and Memberships in Phase 3, Authorization and Invitations in Phase 4, Company Modules in Phase 5, Billing in Phase 6, and Notifications in Phase 7. Phase 5 also revalidated Plugin Manager in its existing structure. The findings behind the target are in [01](01-current-architecture-audit.md) and the file-by-file mapping is in [03](03-file-migration-mapping.md).

## 1. Layers

| Area | Style |
|---|---|
| `backend/` | Modular monolith; each Django app uses Controller → Service → Repository |
| `frontend/` | Feature-based layers: `app` → `features` → `shared` |
| `plugins/` | The same layers as a backend module, inside each plugin package |
| `packages/` | Shared SDK, unchanged |

| Layer | Owns | Must not |
|---|---|---|
| `controllers` | DRF views: authentication and permission classes, request parsing, calling services, mapping exceptions to status codes, building the response | Contain multi-step business rules or multi-model writes |
| `serializers` | Input validation, output shape | Send email, call external systems |
| `permissions` | DRF permission classes and access checks | Write data |
| `services` | Business rules, workflows, `transaction.atomic`, `on_commit`, locking order | Import controllers, build HTTP responses |
| `repositories` | Named queries that are reused, locked, or tenant-scoped with several joins | Open transactions, check permissions, make decisions, wrap a single ORM call |
| `integrations` | Google, Razorpay and SMTP calls | Contain business rules |
| `models.py` | Schema and model-level constraints | Change in this refactoring |

Framework entry points stay at the app root because Django, Celery, Channels or the plugin loader find them by path: `apps.py`, `models.py`, `admin.py`, `urls.py`, `tasks.py`, `consumers.py`, `plugin.py`, `migrations/`, `management/`, `templates/`.

## 2. Structural rules

1. **A layer with one file is a module (`services.py`). A layer with several files is a package (`services/`).** A package is created only when a file is split or several files already exist. This avoids empty folders, and packages that hold one file plus an empty `__init__.py`.
2. **No re-exporting `__init__.py` files.** When `services.py` becomes `services/`, callers are updated to the exact submodule. A re-export would create two import paths, and `patch()` on the re-export would silently not affect the code under test.
3. **Existing class and function names do not change**, only their module path. Two private helpers lose their leading underscore because they become shared. Every new name is marked in [03](03-file-migration-mapping.md).
4. **Repositories are plain functions**, with no base class and no interface. `company` is a required argument whenever a query lists tenant data. Functions that lock start with `lock_`, return an evaluated instance and are called inside the service's transaction.
5. **DRF exceptions already raised by services stay.** Replacing them with domain exceptions would be a rewrite that could change responses.
6. **Plugin-facing paths are stable:** `apps.authorization.access`, `apps.authorization.catalog`, `apps.company_modules.permissions`, `apps.memberships.permissions.company_access`, `apps.memberships.models`, `apps.notifications.services`, `apps.accounts.models`.

### Where repositories are used

| Module | Repository | Why |
|---|---|---|
| memberships | Yes | Member list query with prefetch; identical membership lookup in two places |
| authorization | Yes | Role query with permissions repeated three times; module-aware permission query |
| invitations | Yes | Locked lookup by token hash repeated three times; company list query |
| company_modules | Yes | Installation queries, one of them used by another module |
| platform_admin | Yes | Annotated company query; module installation query |
| HRMS | Yes | Scoped attendance, leave and balance queries |
| accounts, companies | No | Simple one-off ORM calls |
| billing | No | `get_company_subscriptions` is one function; each locked query belongs to one workflow |
| notifications | No | Recipient queries are part of the plugin-facing `services.py`; the feed query is also its access check |
| plugin_manager, common | No | Already organised; no queries |

## 3. Backend

```text
backend/
├── manage.py, requirements.txt, templates/emails/        unchanged
├── config/                                               unchanged
└── apps/
    ├── accounts/
    │   ├── controllers/   csrf, email_verification, google_login, login, logout,
    │   │                  password_reset, profile, registration, token_refresh
    │   ├── serializers/   google_login, login, password_reset, profile,
    │   │                  registration, token_refresh
    │   ├── services/      auth_cookies, email_verification, google_account,
    │   │                  password_reset, registration
    │   ├── integrations/  google_auth, email_sender, password_reset_email
    │   ├── tests/         test_google_account, test_google_login_api
    │   └── migrations/, admin.py, apps.py, models.py, urls.py
    ├── companies/
    │   ├── controllers/   profile, onboarding
    │   ├── serializers/   company, onboarding
    │   └── services.py, permissions.py, migrations/, admin.py, apps.py, models.py, urls.py
    ├── memberships/
    │   ├── controllers/   context, selection, management
    │   ├── serializers/   context, selection, management
    │   ├── services/      access_tokens, members
    │   ├── permissions/   company_access, company_management
    │   └── repositories.py, tests.py, migrations/, admin.py, apps.py, models.py, urls.py
    ├── authorization/
    │   ├── controllers/   roles, permissions
    │   ├── services/      permission_registration, roles, membership_roles, provisioning
    │   ├── tests/         + __init__.py (added in Phase 1), so all ten files are discovered
    │   ├── management/commands/
    │   └── access.py, catalog.py, repositories.py, permissions.py, serializers.py,
    │       migrations/, admin.py, apps.py, models.py, urls.py
    ├── invitations/
    │   ├── controllers/   management, acceptance
    │   ├── services/      tokens, management, acceptance
    │   └── integrations.py, repositories.py, permissions.py, serializers.py, tests.py,
    │       migrations/, admin.py, apps.py, models.py, urls.py
    ├── plugin_manager/    unchanged
    ├── company_modules/
    │   ├── services/      catalog, lifecycle
    │   ├── tests/         test_api, test_plugin_access, test_services
    │   └── controllers.py, repositories.py, permissions.py, serializers.py,
    │       migrations/, admin.py, apps.py, models.py, urls.py
    ├── billing/
    │   ├── controllers/   pricing, subscriptions, payments, webhooks
    │   ├── services/      entitlements, notifications, payments, pricing,
    │   │                  subscriptions, webhooks
    │   ├── integrations/  razorpay
    │   ├── tests/, management/commands/
    │   └── permissions.py, serializers.py, migrations/, admin.py, apps.py, models.py, urls.py
    ├── notifications/
    │   ├── controllers/   feed, preferences
    │   ├── tests/         test_notifications, test_core_events
    │   └── services.py, events.py, core_events.py, realtime.py, consumers.py, tasks.py,
    │       serializers.py, migrations/, admin.py, apps.py, models.py, urls.py
    ├── platform_admin/
    │   ├── controllers/   overview, companies, modules
    │   ├── tests/
    │   └── services.py, repositories.py, permissions.py, pagination.py, serializers.py,
    │       migrations/, admin.py, apps.py, models.py, urls.py
    └── common/            unchanged (decision D4 deferred)
```

`billing/integrations/` stays a package because it is the existing `gateways/` package renamed. `notifications/services.py` stays one file because plugins import it by that path.

## 4. Plugins and packages

```text
plugins/
├── hrms/
│   ├── pyproject.toml                          unchanged
│   └── src/pulse_plugin_hrms/
│       ├── controllers/   base, dashboard, employees, organization, attendance, leave
│       ├── serializers/   employees, organization, attendance, leave
│       ├── services/      scope, employees, attendance, leave, dashboard
│       ├── repositories.py, permissions.py, notifications.py, tasks.py
│       └── plugin.py, apps.py, models.py, urls.py, migrations/, templates/
└── project-management/                         unchanged
packages/
└── pulse-plugin-sdk/                           unchanged
```

The Project Management plugin is a manifest and one endpoint, so layers would be empty folders. The SDK is one contract file with no Django dependency, and the audit found nothing that requires changing it.

## 5. Frontend

```text
frontend/src/
├── main.tsx
├── app/
│   ├── App.tsx, App.css
│   ├── layouts/   DashboardLayout.tsx, PlatformAdminLayout.tsx, PlatformAdminLayout.css
│   ├── routes/    GuestRoute, ProtectedRoute, ProtectedPermissionRoute,
│   │              ProtectedPlatformAdminRoute
│   └── styles/    index.css, theme.css
├── features/
│   ├── auth/            api.ts, types.ts, AuthContext.tsx, components/, pages/
│   ├── authorization/   api.ts, types.ts, PermissionContext.tsx, pages/
│   ├── billing/         api.ts, types.ts, pages/
│   ├── companies/       api.ts, types/, onboardingRoute.ts, layouts/, pages/
│   ├── dashboard/       pages/
│   ├── hrms/            api.ts, types.ts, useLinkedRecord.ts, components/, layouts/, pages/
│   ├── members/         api/, types/, pages/
│   ├── modules/         api.ts, types.ts, pages/
│   ├── notifications/   api.ts, types.ts, utils.ts, NotificationContext.tsx,
│   │                    components/, pages/
│   └── platform-admin/  api.ts, types.ts, pages/
└── shared/
    ├── api/axios.ts
    ├── components/      ConfirmDialog.tsx, PasswordInput.tsx
    └── utils/companySession.ts
```

Files move and import specifiers change; nothing else. There are no JSX, CSS, hook, state or route changes, no path aliases, and no barrel (`index.ts`) files. Large pages such as `ModulesPage.tsx` (1,129 lines) move whole, because splitting them would change code rather than organise it.

## 6. Dependency rules

### Inside a backend module

```text
urls → controllers → serializers / permissions / services → repositories → models
                                                  services → integrations
tasks, consumers, management commands → services / repositories
```

- Controllers may use a repository or the ORM directly for a plain read.
- Serializers keep their existing query validation and, in HRMS, their existing calls into services.
- Permission classes may use repositories.
- Repositories import only models.

### Between modules

| Allowed | Not allowed |
|---|---|
| Another module's `services`, `repositories`, `permissions`, `access`, `models` | Another module's `controllers` or `serializers` |
| Core → `apps.notifications.core_events` | Core application code → a concrete plugin package. The Beat entry in settings names an HRMS task as a string; that stays |
| Plugin → the stable paths in rule 6 | Plugin → another plugin, or core internals outside those paths |
| SDK → standard library | SDK → Django, `apps.*` or a plugin |

The lazy (function-level) imports listed in [04, section 1](04-dependency-and-risk-analysis.md#1-circular-imports) are deliberate and stay lazy.

`authorization/__init__.py`, `authorization/catalog.py` and all of `plugin_manager` except `models.py`, `services.py` and `apps.py` can be imported while settings load, so they must never import models.

### Frontend

| Layer | May import |
|---|---|
| `app` | `features`, `shared` |
| `features/x` | `shared`; another feature's API, types, context, utilities or components, but not its pages |
| `shared` | `shared` only |

One existing exception is kept: `DashboardPage` embeds `HrmsDashboardPage`. Removing it would change the UI composition.

## 7. Decisions and status

The approval decisions of the planning review are recorded here. Remaining items are the ones still in progress.

| ID | Decision | Status | Effect on the plan |
|---|---|---|---|
| D1 | One-file layers | Approved | A layer becomes a package only when it has several files or responsibilities |
| D2 | Discovery of `authorization/tests` | Approved; done in Phase 1 | All 96 tests are found by default |
| D3 | HRMS tests move into the plugin | Conditional move deferred in Phase 8 | Plain `manage.py test` omits tests in the editable plugin package. All nine modules stay under `apps.company_modules.tests`. |
| D4 | Removal of the `common` app | Deferred | `common` is kept unchanged |
| D5 | Removal of unused files | Deferred | Files stay unless removal is strictly needed by an approved structural change. Cleanup is separate work |
| D6 | Existing application defects | Approved | Defects are not fixed during refactoring; the register is section 7 of [01](01-current-architecture-audit.md#7-problems-identified-not-fixed) |
| D7 | Five failing authorization tests | Conditionally approved; done in Phase 1 | Cause was the test fixture (no core permissions seeded). Assertions unchanged |
