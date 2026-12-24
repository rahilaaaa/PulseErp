# 06 – Validation and Acceptance Plan

## 1. Conditions for running the checks

- PostgreSQL must be reachable. Django creates and removes a separate test database; the development database is not used by tests.
- Commands are for Git Bash on Windows. Backend commands run from `backend/` with `../.venv/Scripts/python.exe`; frontend commands run from `frontend/`.
- Baseline files are stored outside the repository, for example in `$HOME/pulse-baseline`.

```bash
export PY=../.venv/Scripts/python.exe
export BASE="$HOME/pulse-baseline"; mkdir -p "$BASE"
```

## 2. Standard checks

| ID | Check | Command | Pass |
|---|---|---|---|
| V1 | System check | `$PY manage.py check` | No issues |
| V2 | Schema | `$PY manage.py makemigrations --check --dry-run` | "No changes detected" |
| V3 | All backend tests | `$PY manage.py test --noinput` from `backend/` | All pass **and** the count matches section 3. No test may be missing or run twice. See the Phase 8 D3 result below. |
| V4 | Module tests | `$PY manage.py test --noinput apps.<module>` | All pass |
| V5 | Contract snapshot | Script below, compared with the baseline | No difference |
| V6 | Isolated imports | Script below | No failures |
| V7 | Transactions and locks | Script below | Same totals as the baseline |
| V8 | Frontend | Commands below | Type check and build pass, no new lint warnings, same CSS hash |

### V5: contract snapshot

Records every route in order, with its name, view class and permission classes, plus Celery tasks, the Beat schedule, app labels and plugins. It contains no module paths, so a correct refactoring produces an identical file.

Save as `$BASE/snapshot.py`:

```python
import os, sys
sys.path.insert(0, os.getcwd())
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
import django
django.setup()
from django.apps import apps
from django.conf import settings
from django.urls import URLPattern, get_resolver
from config.celery import app as celery_app


def walk(patterns, prefix="", namespace=""):
    for item in patterns:
        route = prefix + str(item.pattern)
        if isinstance(item, URLPattern):
            view = getattr(item.callback, "view_class", item.callback)
            permissions = [p.__name__ for p in getattr(view, "permission_classes", [])]
            print(route, namespace, item.name, getattr(view, "__name__", view), permissions,
                  getattr(view, "permission_map", None))
        else:
            walk(item.url_patterns, route, f"{namespace}:{item.namespace or ''}")


walk(p for p in get_resolver().url_patterns if not str(p.pattern).startswith("admin"))
celery_app.loader.import_default_modules()
print(sorted(name for name in celery_app.tasks if not name.startswith("celery.")))
print({key: value["task"] for key, value in celery_app.conf.beat_schedule.items()})
print([config.label for config in apps.get_app_configs()])
print([m.key for m in settings.PULSE_PLUGIN_REGISTRY.get_all_plugins()], settings.PULSE_PLUGIN_DISCOVERY_ERRORS)
```

```bash
export PYTHONHASHSEED=0    # keeps the printed order of permission sets stable
$PY "$BASE/snapshot.py" > "$BASE/contract-baseline.txt"      # once, in Phase 1
$PY "$BASE/snapshot.py" | diff "$BASE/contract-baseline.txt" -   # every phase
```

The snapshot does not show permissions that a view builds in `get_permissions()` or checks inside a method. Tests and code review cover those (S1). The snapshot should be identical in every phase, because `common` is kept (D4 deferred).

### V6: isolated imports

Imports each module in a fresh interpreter, which reveals import cycles that depend on loading order.

```bash
export PY DJANGO_SETTINGS_MODULE=config.settings PYTHONDONTWRITEBYTECODE=1
git ls-files -co --exclude-standard 'apps/*.py' \
  | grep -vE '/(migrations|tests)/|tests?\.py$|test_.*\.py$' \
  | sed 's/\.py$//; s#/__init__$##' | tr / . \
  | xargs -P 8 -I{} sh -c '$PY -c "import django; django.setup(); import {}" || echo "FAILED {}"'
```

With eight parallel processes this took about six minutes for 149 modules on the audit machine. In Phase 8, add the HRMS modules to the list.

### V7: transactions and locks

```bash
grep -rhoE "transaction\.atomic|select_for_update|on_commit" apps ../plugins/*/src \
  --include=*.py --exclude-dir=tests --exclude-dir=migrations --exclude='test*.py' | sort | uniq -c
```

Baseline: 68 `transaction.atomic`, 57 `select_for_update`, 7 `on_commit`.

`select_for_update` drops by two in Phase 4, because three identical locked lookups become one. Every other difference must be explained in the review.

### V8: frontend

```bash
npx --no-install tsc -b
npx --no-install oxlint
npx --no-install vite build --outDir "$BASE/dist" --emptyOutDir
sha256sum "$BASE"/dist/assets/*.css
```

Baseline CSS hash: `00edf7ce068cd86310b62907e47be715ae1610b1eaa0a461c3d877c6b1396356`.

## 3. Expected test counts

| Module | Tests |
|---|---:|
| accounts | 31 |
| memberships | 25 |
| invitations | 19 |
| plugin_manager | 8 |
| company_modules, own tests | 52 |
| company_modules, HRMS tests | 63 |
| billing | 19 |
| notifications | 30 |
| platform_admin | 28 |
| Found by the default command before Phase 1 | 275 |
| authorization, not found before Phase 1 | 96 |
| companies, company setup characterization tests (new in Phase 1) | 7 |
| **Total after Phase 1, measured** | **378, all passing** |
| companies, provisioning failure rollback characterization test (new in Phase 3) | 1 |
| **Total after Phase 3, measured** | **379, all passing** |
| invitations, expiration persistence characterization tests (new in Phase 4) | 2 |
| **Total after Phase 4, measured** | **381, all passing** |
| billing, checkout and billing-admin characterization tests (new in Phase 6) | 5 |
| **Total after Phase 6, measured** | **386, all passing** |
| notifications, commit and rollback dispatch characterization tests (new in Phase 7) | 2 |
| **Total after Phase 7, measured** | **388, all passing** |
| HRMS dashboard and balance-list characterization tests (new in Phase 8) | 2 |
| **Total after Phase 8, measured** | **390, all passing** |
| Platform Admin characterization tests (new in Phase 9) | 5 |
| **Total after Phase 9, measured** | **395, all passing** |

Before Phase 1, five of the 96 authorization tests failed, all in `test_module_permission_visibility.py`. Root cause: the test `setUp` did not seed core permissions, so the `roles.permissions.view` row was missing and the owner got 403 from the intended permission check of `CanViewPermissionCatalog`. Phase 1 seeds the core permissions in `setUp` the way deployment does. No assertion changed.

New characterization tests increase the total. No phase may reduce it. A lower number is a failure even when every remaining test passes.

### Phase 2 validation results

Commands ran from `backend/` using `..\.venv\Scripts\python.exe` and the existing PostgreSQL configuration. The focused run finished and removed its test database before the full suite started.

| Check | Observed result |
|---|---|
| `manage.py test --noinput apps.accounts` | 31 of 31 passed in 28.879 seconds |
| `manage.py test --noinput` | 378 of 378 passed in 900.268 seconds with zero skips. Django removed the test database. The expected HRMS invalid-timezone traceback was logged. |
| `manage.py check` | No issues |
| `manage.py makemigrations --check --dry-run` | No changes detected |
| Discovery before and after | 378 unique test IDs in each run, including 31 Accounts, 96 authorization, seven company setup and 63 HRMS tests. The sets matched after mapping the two relocated Accounts test files. |
| V5 contract snapshot before and after | All 100 ordered routes matched, including all 10 Accounts endpoints, their permission classes and authentication classes. App labels, five application task names, the Beat entry and both plugin registrations matched. Plugin discovery reported no errors. |
| V6 isolated imports | 157 of 157 passed. Each backend application module, plus selected plugin and SDK modules, was imported in a fresh Django process. |
| V7 transaction and lock markers | Before and after totals matched at 68 `transaction.atomic`, 57 `select_for_update` and seven `on_commit` references. |
| CSRF smoke check | Django's CSRF-enforcing client received the CSRF cookie from `GET /api/accounts/csrf/`. Login, Google login, logout and refresh each returned 403 for a missing CSRF token. |
| Source comparison | The refresh controller, refresh serializer and cookie helper matched the pre-refactor source. The password reset serializer and controller definitions matched across the split. The services and integrations retained their existing queries, transactions, exception handling and send callbacks. |

Snapshots and test IDs were captured against the Phase 1 working tree and compared with a fresh capture after the move. Google verification was mocked in the tests. Live Google authentication, SMTP, Redis, Celery workers and Beat, browser WebSockets, and Razorpay were outside this validation. The frontend results are from Phase 1.

### Phase 3 validation results

Commands ran from `backend/` using `..\.venv\Scripts\python.exe` and the existing PostgreSQL configuration. Django test runs used the test database sequentially.

| Check | Observed result |
|---|---|
| Before extraction, `manage.py test --noinput apps.companies apps.memberships` | All 32 original tests passed, including the seven Phase 1 company setup tests. |
| Before extraction, `manage.py test --noinput apps.companies.tests.CompanyOnboardingSetupTests.test_setup_rolls_back_when_role_provisioning_fails` | Passed against the original controller. Deactivating a required core permission exercised real role-provisioning failure and rollback. |
| After extraction, `manage.py test --noinput apps.companies apps.memberships` | All 33 tests passed in 458.414 seconds. Companies passed all eight, including the rollback test. Memberships passed all 25. |
| `manage.py test --noinput apps.authorization apps.invitations apps.notifications` | All 145 tests passed in 324.890 seconds, including 96 authorization, 19 invitation and 30 notification tests. |
| `manage.py test --noinput` | All 379 tests passed in 1086.411 seconds with zero skips. Django removed the test database. |
| `manage.py check` | No issues. |
| `manage.py makemigrations --check --dry-run` | No changes detected. |
| Test discovery | The 378 original test IDs were still present. The new rollback characterization test raised the total to 379 unique IDs. |
| V5 contract comparison | All 100 routes matched in order, including the four Companies and five Memberships endpoints. Names, view classes, permission and authentication classes, app labels, Celery task names, Beat registration and plugin registrations matched. |
| V6 isolated imports | 164 of 164 passed across backend application modules and selected plugin and SDK modules, each in a fresh Django process. |
| V7 transaction and lock comparison | Statement-by-statement comparison confirmed the setup lock, membership check, writes and role provisioning occur in the same order. The conflict path exits the atomic block normally before the 409 response. Membership management keeps the tenant-scoped target lock, guards, role replacement, serializer save and events within one transaction in the same order. Totals held at 68 `transaction.atomic`, 57 `select_for_update` and seven `on_commit` references. |
| Tenant filters and permissions | Both tenant lookups still filter by authenticated user and company ID and evaluate with `.first()`. The member list and detail still use the company-scoped query with the same joins and role prefetch. The permission gate and selection action apply the same status checks in the same order. |

This phase used automated tests and source comparison. Live services and browser behavior remain outside this validation.

### Phase 4 validation results

Commands ran from `backend/` using `..\.venv\Scripts\python.exe` and the existing PostgreSQL configuration. Django test runs used the test database sequentially.

| Check | Observed result |
|---|---|
| Before extraction, `manage.py test --noinput apps.authorization apps.invitations` | All 115 original tests passed, including all 96 authorization tests. |
| Before extraction, the two new `InvitationAPITests` expiration checks | Both passed against the original controllers. The tests verify that validation and revocation return their original 400 bodies and persist `expired`. The revoke test also checks `revoked_at` stays empty. |
| After extraction, `manage.py test --noinput apps.authorization apps.invitations` | All 117 tests passed in 259.090 seconds, including 96 authorization and 21 invitation tests. |
| `manage.py test --noinput apps.companies apps.memberships apps.company_modules apps.notifications` | All 178 tests passed in 620.661 seconds, including the 63 HRMS tests discovered under Company Modules. |
| `manage.py test --noinput` | All 381 tests passed in 611.940 seconds with zero skips. Django removed the test database. |
| `manage.py check` | No issues. |
| `manage.py makemigrations --check --dry-run` | No changes detected. |
| Management command discovery | `seed_core_permissions --help`, `sync_plugin_permissions --help` and `sync_system_role_permissions --help` all passed. The system role sync command source is unchanged. |
| Test discovery | All 379 prior test IDs were present. The two new characterization tests raised the total to 381 unique IDs. |
| V5 contract comparison | All 100 ordered routes matched, including four Authorization and six Invitations endpoints. Names, view classes, permission and authentication classes, app labels, Celery tasks, Beat registration and both plugin registrations matched. |
| V6 isolated imports | All 177 backend, plugin and SDK module checks passed in fresh Django processes. |
| V7 lock and transaction comparison | Three identical token-lock query definitions became one, reducing `select_for_update` references from 57 to 55. Counts stayed at 68 `transaction.atomic` and seven `on_commit` references. Source comparison confirmed immediate evaluation inside the original transaction at each of the three call sites, the separate tenant-scoped revoke lock, and the original commit and notification order. |

Phase 4 validation covers the PostgreSQL test environment and mocked integration paths. Live email delivery, external providers, browser WebSockets, Redis, Celery workers and Beat remained outside this validation.

### Phase 5 validation results

Commands ran from `backend/` using `..\.venv\Scripts\python.exe` and the existing PostgreSQL configuration, with test runs sequenced on the shared test database.

| Check | Observed result |
|---|---|
| Before refactoring, `manage.py test --noinput apps.plugin_manager apps.company_modules` | 123 tests ran. PostgreSQL reported `DiskFull` in the HRMS same-company reporting manager test during fixture creation. Django removed the test database. The affected test passed when rerun by its full test label against the original implementation. |
| After refactoring, `manage.py test --noinput apps.plugin_manager apps.company_modules` | All 123 tests passed in 1411.498 seconds, including the affected HRMS test. |
| `manage.py test --noinput apps.authorization apps.billing apps.memberships apps.notifications` | All 170 tests passed in 854.476 seconds, including 96 Authorization and 19 Billing tests. |
| `manage.py test --noinput` | All 381 tests passed in 914.767 seconds with zero skips. Django removed the test database. |
| Test discovery before and after | All 381 unique IDs matched, including 8 Plugin Manager, 115 Company Modules, 63 HRMS within Company Modules, and 96 authorization tests. No characterization tests were needed for the file split. |
| V5 contract comparison | All 100 ordered routes matched, including the six Company Modules endpoints. App labels, task names and the Beat entry matched. |
| `manage.py check` | No issues. |
| `manage.py makemigrations --check --dry-run` | No changes detected. |
| Plugin and SDK comparison | The installed `hrms` and `project_management` entry points loaded and validated against SDK API 1.0. Entry-point targets, all manifest fields and permissions, URL registration, app labels and registry contents matched. Discovery reported no errors. |
| V6 isolated imports | All 180 backend, plugin and SDK module checks passed in fresh Django processes. |
| V7 source comparison | All twelve moved definitions and six controller classes matched their original syntax. Atomic decorators, row locks, query evaluation, tenant filters, guards, entitlement checks, writes and event calls retained their original order. The totals stayed at 68 `transaction.atomic`, 55 `select_for_update` and seven `on_commit` references. |

PostgreSQL's data volume had limited free space during the baseline run. Phase 5 validation covers automated tests and local plugin discovery. Live billing, email, Redis, browser WebSockets and Celery workers remain outside this validation.

### Phase 6 validation results

Commands use the existing virtual environment and PostgreSQL configuration from `backend/`. The PostgreSQL data volume had about 350 MiB free at the initial check and no prior Django test process was running. Test processes use the database sequentially.

| Check | Observed result |
|---|---|
| Before extraction, `manage.py test --noinput apps.billing` | All 19 original tests passed. |
| Before extraction, five new checkout and billing-admin tests | All passed against the original controllers. Free, unavailable, missing-price and zero-price rejections retain their response bodies, and an active ordinary member is denied before request validation. A separate local signed fixture also verified the existing failed-installation outcome recorded as P16. |
| After extraction, `manage.py test --noinput apps.billing` | All 24 tests passed in 87.344 seconds. This includes all 19 original tests, duplicate webhook coverage and the five characterization tests. |
| `manage.py test --noinput apps.company_modules apps.authorization apps.memberships apps.notifications apps.platform_admin` | All 294 tests passed in 1055.479 seconds, including all 96 authorization and 63 HRMS tests. |
| `manage.py test --noinput` | All 386 tests passed in 807.192 seconds with zero skips. Django removed the test database. The run started with about 279 MiB free on the PostgreSQL data drive and completed without a storage error. |
| Test discovery before and after | All 381 prior IDs matched. The five new tests raised the count to 386 unique IDs, and all 63 HRMS tests remained in Company Modules. |
| V5 contract comparison | All 100 ordered routes matched, including nine Billing routes under each mount. Authentication and permission classes, plugin registrations, application labels, task names and the Beat entry matched. |
| V6 isolated imports and plugin manifests | All 185 module imports passed in fresh Django processes. Both installed plugins validated against SDK API 1.0, and their entry points, manifests and app labels matched Phase 5. |
| `manage.py check` and `manage.py makemigrations --check --dry-run` | No issues and no changes detected. |
| Source and transaction comparison | Nine controller definitions and the extracted helpers matched after normalizing the two approved helper names. The adapter source matched byte for byte. The payment, webhook, subscription, entitlement and notification services retained their original calculations, tenant lookups, lock and savepoint order, callbacks and errors. Counts stayed at 68 `transaction.atomic`, 55 `select_for_update` and seven `on_commit` references. |
| `manage.py expire_subscriptions --help` | The existing management command loaded. The command source and scheduler configuration were preserved. |

The automated checks use mocks and local signed webhook fixtures. Live Razorpay and manual purchase checks are outside this execution.

### Phase 7 validation results

Commands ran from `backend/` using the existing virtual environment and PostgreSQL configuration. The data drive initially had about 731 MiB free, compared with about 279 MiB before the successful Phase 6 full suite. The development database was approximately 14 MiB and the configured test database had zero active sessions. On resumption the drive had about 12.7 GiB free. The related and isolated import runs were repeated because the previous process results were unavailable. Test processes ran sequentially.

| Check | Observed result |
|---|---|
| Before extraction, `manage.py test --noinput apps.notifications` | All 30 original tests passed in 137.023 seconds. |
| Before extraction, the two new dispatch characterization tests | Both passed against the original service. Captured commit callbacks deferred push and email, pushed before queuing email, and disappeared on rollback along with the notification row. |
| After extraction, `manage.py test --noinput apps.notifications` | All 32 tests passed in 185.945 seconds, including the WebSocket and commit callback tests. |
| `manage.py test --noinput apps.companies apps.memberships apps.authorization apps.invitations apps.company_modules apps.billing apps.platform_admin` | All 317 tests passed with zero skips. Django removed the test database. |
| `manage.py test --noinput` | All 388 tests passed in 1720.993 seconds with zero skips. Django removed the test database. The data drive had about 26.2 GiB free at the final check. |
| Test discovery comparison | All 386 original tests match after mapping the two test modules to their new paths. The two additions bring the total to 388 unique IDs. |
| V5 contract comparison | All 100 ordered routes matched. Authentication and permission classes, plugins and app labels matched. The separate ASGI and catalog snapshot matched `ws/notifications/`, `NotificationConsumer`, ticket lifetime and all 18 event definitions. |
| V6 isolated imports | All 187 backend, plugin and SDK module checks passed in fresh Django processes. |
| Celery and Beat | The local Celery registry exposed `apps.notifications.tasks.send_notification_email` before and after, with the same retry settings. The original shorthand `notifications.send_notification_email` differs from the registered name. All application tasks and the existing Beat entry matched. No task was invoked for the registry comparison. |
| `manage.py check` and `manage.py makemigrations --check --dry-run` | No issues and no changes detected. |
| Source and transaction comparison | Existing notification service definitions and delivery files matched. Feed access, read operations and ticket construction matched. Preference defaults, visibility, user filters and write order matched after extraction. Totals stayed at 68 `transaction.atomic`, 55 `select_for_update` and seven `on_commit` references. |

The tests exercise ASGI with the in-memory channel layer and use local mail capture or mocked dispatch. Live Redis, Celery workers, SMTP and browser WebSockets remained outside this validation.

### Phase 8 validation results

Phase 8 is complete and ready for review. It used the existing editable HRMS package at `plugins/hrms/src/pulse_plugin_hrms` and the existing virtual environment and PostgreSQL 18 configuration. The PostgreSQL data drive had 24.98 GiB free at preflight and 24.99 GiB free before the final Celery smoke test. All test processes ran sequentially from `backend/`.

#### Source layout before and after

This tree shows the tracked files common to both layouts.

```text
plugins/hrms/
├── pyproject.toml
└── src/
    ├── pulse_plugin_hrms.egg-info/
    │   ├── PKG-INFO
    │   ├── SOURCES.txt
    │   ├── dependency_links.txt
    │   ├── entry_points.txt
    │   ├── requires.txt
    │   └── top_level.txt
    └── pulse_plugin_hrms/
        ├── __init__.py
        ├── apps.py
        ├── models.py
        ├── notifications.py
        ├── permissions.py
        ├── plugin.py
        ├── tasks.py
        ├── urls.py
        ├── migrations/
        │   ├── __init__.py
        │   ├── 0001_initial.py
        │   ├── 0002_attendancerecord_attendancecorrection_and_more.py
        │   ├── 0003_leaverequest_leaverequesthistory_leavetype_and_more.py
        │   └── 0004_leaverequest_reporting_manager.py
        └── templates/pulse_plugin_hrms/emails/
            ├── leave_decided.html
            ├── leave_decided.txt
            ├── leave_submitted.html
            └── leave_submitted.txt
```

The original package also contained `views.py`, `services.py` and `serializers.py`. These branches replace them under `src/pulse_plugin_hrms/`.

```text
├── controllers/
│   ├── __init__.py
│   ├── attendance.py
│   ├── base.py
│   ├── dashboard.py
│   ├── employees.py
│   ├── leave.py
│   └── organization.py
├── repositories.py
├── serializers/
│   ├── __init__.py
│   ├── attendance.py
│   ├── employees.py
│   ├── leave.py
│   └── organization.py
└── services/
    ├── __init__.py
    ├── attendance.py
    ├── dashboard.py
    ├── employees.py
    ├── leave.py
    └── scope.py
```

`HRMSHomeView` moved from `urls.py` into `controllers/dashboard.py`. The leave-request loader moved from `notifications.py` into `repositories.py`. The URL file imports the new controllers, the three leave email tasks use the repository loader, and the auto-checkout task lazily imports its service. Outside the plugin, Phase 8 changes only HRMS test imports, one patch target, two characterization tests and these planning documents.

The plugin retains its Companies model relationships, Memberships lookups and active-company guard, Authorization catalog and permission lookups, Company Modules entitlement guard, and Plugin Manager manifest registration. Notifications still use the existing Notifications services and their Channels delivery. Leave email still resolves the recipient through Accounts. Celery discovery and the Pulse Plugin SDK entry point keep their original integration paths.

#### Extracted logic and repository responsibilities

- `ensure_leave_balances` runs the existing active-leave-type loop for the employees selected by each balance endpoint. The list endpoint retains the active-employee and optional employee-ID filters. The self endpoint retains its membership lookup. The original per-balance transaction remains in `sync_leave_balance`. Synchronization finishes before the list response evaluates its query.
- `dashboard_team_sections` computes the existing HR and team totals. It retains the separate capability checks, company and reporting-manager filters, local date and joining-date boundary, distinct attendance counts, and the exclusion of self from pending approvals. Self-service widgets and their serialization stay in the controller. The existing read-only leave balance projection moved as a whole.
- `employees_with_relations` consolidates the repeated company-filtered directory query and its four eager-loading paths. The controller still selects the authorized employee IDs.
- `attendance_records_for`, `leave_balances_for` and `leave_requests_for` centralize tenant-scoped reads for already-authorized employees. They return lazy QuerySets and retain existing joins, history prefetches, ordering and endpoint-specific filters and aggregations.
- `load_leave_request` shares the existing eager-loading query among the email tasks. Its lookup by globally unique request ID serves internal task payloads. Tenant-scoped API lookups still use the user-facing authorization paths.

#### Preservation evidence

| Area | Evidence |
|---|---|
| Employee management | Directory and profile scope, membership linking, relationship validation, IDs and status handling moved with the existing serializer and service bodies. Focused cases cover creation, edits, duplicate identifiers, foreign relationships and module entitlement. |
| Leave management | Existing duration, half-day and holiday rules, overlap and balance checks, history, manager selection, self-approval denial and cancellation remain in the moved definitions. Focused tests cover concurrent decisions, competing reservations, approval versus cancellation and repeat cancellation on PostgreSQL. |
| Attendance | Check-in and check-out retain employee-first locking, the open-record query and duplicate handling. Automatic checkout retains its per-record lock, local-midnight cutoff and failure isolation. Corrections retain their audit write and notification call. Focused tests cover tenant access, local dates, open sessions, corrections and auto-checkout. |
| Holidays | The atomic create and update hooks and the holiday notification policy moved intact. Tests cover in-app announcements and suppression for past holidays. |
| Dashboard and balances | New tests pin mixed company-wide attendance and team employee and leave totals, including the company-local date, and balance materialization at a company-local leave-year boundary. Existing tests cover self widgets, HR visibility, allocation updates and entitlement checks. |
| Tenant isolation and permissions | Authorization still comes from the existing membership and module guards, permission maps and HRMS scope functions. Controllers continue to resolve employee scope before database evaluation. The before-and-after contract captures both permission maps and the HRMS manifest's permission catalog. |
| Transactions and callbacks | Syntax-tree comparison matched all 26 existing service functions, all 13 serializers, 26 unchanged view definitions plus the home view, and all 19 notification and loading functions. Leave submission still locks the employee and then the leave type before balance synchronization. Decisions and cancellations still lock the request before updating status, recording history and updating balances. Check-in and check-out still lock the employee before an open attendance record. The existing nested atomic scopes in employee creation and attendance correction moved intact. Notification calls and commit callbacks kept their original placement. PostgreSQL tests cover leave lock outcomes, and callback tests cover deferred dispatch and broker-error handling. |
| Notifications | The existing event IDs, recipients, preference checks, email scheduling and commit callbacks remain in the original integration. Tests cover leave submissions and decisions, withdrawals, attendance corrections, manager assignments and holiday announcements. The core email task retains the registered name `apps.notifications.tasks.send_notification_email`. |
| Plugin and SDK | Both installed entry points, manifests, app labels and URL mounts matched with no discovery errors. HRMS remains SDK API 1.0. Model definitions, migrations, template paths and package metadata show no Phase 8 changes. The Project Management and SDK source trees show no Phase 8 changes. |

#### D3 and test identity

Django discovered 388 original IDs including 63 HRMS IDs from the nine modules below. A temporary test in the proposed plugin `tests/` package was discovered zero times by plain discovery and once with the explicit `apps pulse_plugin_hrms` labels. The probe was removed. The 63 original tests remain in their original modules and each original test ID maps to itself, including its class and method suffix.

| Prefix under `apps.company_modules.tests` | Original IDs retained | Added |
|---|---:|---:|
| `test_hrms_attendance` | 6 | 0 |
| `test_hrms_auto_checkout` | 3 | 0 |
| `test_hrms_dashboard_integration` | 7 | 1 |
| `test_hrms_employee_edit` | 3 | 0 |
| `test_hrms_employee_management` | 5 | 0 |
| `test_hrms_leave_approval_flow` | 22 | 0 |
| `test_hrms_leave_concurrency` | 4 | 0 |
| `test_hrms_leave_management` | 8 | 1 |
| `test_hrms_notifications` | 5 | 0 |
| **Total** | **63** | **2** |

Plain discovery after the change returned 390 unique test IDs. The only additions were `test_dashboard_combines_company_attendance_and_team_employee_and_leave_totals` and `test_balance_list_creates_only_scoped_active_balances_for_company_local_year`. Every expected ID appeared exactly once in the corresponding focused, related and full execution logs. This applies the D3 fallback and preserves the usual unlabeled validation command and discovery infrastructure.

#### Contract and execution checks

Run the focused command from `backend/` in PowerShell. It takes its labels from the retained HRMS files under Company Modules.

```powershell
$hrmsLabels = Get-ChildItem apps/company_modules/tests/test_hrms_*.py |
    ForEach-Object { "apps.company_modules.tests." + $_.BaseName }
..\.venv\Scripts\python.exe manage.py test --noinput @hrmsLabels
```

| Check | Observed result |
|---|---|
| Original HRMS suite | 63 of 63 passed in 231.294 seconds, zero skips. |
| New tests before extraction | Both passed against the original implementation in 3.208 seconds. |
| Focused HRMS suite after extraction | All 65 tests passed in 360.807 seconds with zero skips. The test runner removed the PostgreSQL test database. |
| Related applications | All 278 tests passed in 811.881 seconds with zero skips using `manage.py test --noinput apps.company_modules apps.authorization apps.memberships apps.notifications apps.plugin_manager`. The test runner removed the PostgreSQL test database. |
| Django system and migration checks | `manage.py check` reported zero issues. `manage.py makemigrations --check --dry-run` reported no changes. |
| Full backend suite | Plain `manage.py test --noinput` passed all 390 tests in 864.167 seconds with zero skips. This includes all 388 originals, 96 Authorization tests, 32 Notifications tests and 24 Billing tests. The test runner removed the PostgreSQL test database. |
| Contract comparison | All 100 ordered REST routes matched, including all 31 HRMS routes, their names, methods, authentication and permission classes, and permission maps. Cancel still precedes the generic action route. The `ws/notifications/` route and consumer matched. |
| Extraction comparison | The four scoped repository queries compiled to the original PostgreSQL SQL and parameters, with matching prefetches and lazy evaluation. Dashboard aggregation statements matched after accounting for the extracted result dictionary. Django loaded all four original leave email templates. |
| Isolated imports | 214 modules passed in fresh Django interpreters, including 27 HRMS modules and six Project Management and SDK modules. |
| Celery registry and Beat comparison | All four HRMS tasks retained their names under `pulse_plugin_hrms.tasks` (`auto_checkout_open_sessions`, `notify_leave_submitted`, `notify_leave_decided`, and `send_leave_email`). The core notification email task also matched. Signatures and captured retry settings matched. Beat retained `hrms-auto-checkout-open-sessions` every five minutes and UTC scheduler timezone. |
| Automatic checkout through Beat and a worker | In a separate process, Beat dispatched the task with the original five-minute schedule and a due entry. An embedded Celery worker consumed it over the in-memory transport and closed one open session at midnight in `Asia/Kolkata`. The probe verified the persisted checkout time and status and removed its isolated PostgreSQL database. |
| Git working tree | `git diff --check` passed. The branch remains `feat/real-time` at `ab0d5b5`, with prior implementation and planning work preserved and the Phase 8 changes uncommitted. |

The pre-existing defect register remains in the [architecture audit](01-current-architecture-audit.md). Phase 8 preserved the leave-year edge case (P7), decision balance expression (P8) and packaging limitation (P13). The Phase 8 review confirmed no new HRMS defects. The HRMS attendance logger retains its original category.

The Celery smoke test used an in-memory transport with no external broker. Live Redis, deployed workers and Beat, SMTP, and browser integration were outside this validation. The D3 fallback is the source migration plan's only scope deviation. Phase 9 began after Phase 8 approval.

### Phase 9 validation results

Phase 9 is complete and ready for review. The refactor used the existing virtual environment and PostgreSQL 18 configuration. PostgreSQL was running, and its data drive had 25.00 GiB free at preflight and approximately 24.00 GiB at the final verification. The Django test processes ran sequentially from `backend/` and removed their test databases.

#### Source layout before and after

These tracked files are common to both Platform Admin layouts.

```text
backend/apps/platform_admin/
├── __init__.py
├── admin.py
├── apps.py
├── migrations/
│   └── __init__.py
├── models.py
├── pagination.py
├── permissions.py
├── serializers.py
├── services.py
├── tests/
│   ├── __init__.py
│   ├── test_companies.py
│   ├── test_modules.py
│   ├── test_overview.py
│   └── test_permissions.py
└── urls.py
```

Before Phase 9, the same app also contained `views.py`. Its eight views moved under `controllers/`. The two mapped queries moved into the new repository module.

```text
backend/apps/platform_admin/
├── controllers/
│   ├── __init__.py
│   ├── companies.py
│   ├── modules.py
│   └── overview.py
└── repositories.py
```

The URL declarations, route names, order and nested Billing include are text-identical. Only their controller imports changed. Existing serializers, pagination and permission modules keep their paths. The five additions to the tests are in the original `test_companies.py`, `test_modules.py` and `test_permissions.py`. Every original test ID and assertion remains.

Common is intact under D4. Its `__init__.py`, `admin.py`, `apps.py`, `models.py`, `tests.py`, `views.py` and `migrations/__init__.py` remain in place. Django still registers `apps.common.apps.CommonConfig` under the label `common`.

#### Mapped extractions

| Operation | Original responsibility and Phase 9 location |
|---|---|
| `set_company_status` | Moves the status assignment, update timestamp, atomic save and company-status event from the lifecycle controller into `services.py`. Company lookup, action selection, duplicate-status checks, response text and API serialization remain in the controller. |
| `get_platform_admin_companies_queryset` | Moves the existing reusable annotated company query to `repositories.py`. It produces the same three distinct counts for company listing and detail. Query-parameter validation, search, ordering with ID as a tiebreaker and pagination remain at the API boundary. |
| `companies_with_module_installed` | Names the cross-company installed-module query in `repositories.py`. It keeps the module-key and installed-status filters, `select_related("company")`, and company name and ID ordering. Catalog synchronization and the module-existence check still run before the lazy QuerySet is returned. |
| Overview and module summary | Existing service bodies remain in `services.py` with the original aggregations, defaults and query order. |

#### Preservation evidence

| Area | Evidence |
|---|---|
| Company lifecycle | Original tests cover successful suspension and reactivation, repeated suspension, rejection of unknown actions and the read-only status field on profile updates. The new repeated-activation test pins the HTTP 400 body and checks the timestamp and callbacks. The existing branches continue to operate on the pending, active and suspended states. |
| Platform authorization and Super Admin | The original `IsPlatformAdmin` class and its Billing and Notifications import path are intact. The access endpoint keeps its separate authentication requirement. New tests verify active superuser access, inactive superuser rejection, and denial of lifecycle changes to active company owners, admins and members. Account and Django administration code is outside the change. |
| Dashboard and reporting | The original overview and module summary functions match structurally. This preserves status-based company and user counts, active membership counts, installed module counts, the catalog ordering and zero totals for modules without installations. Existing overview and module tests cover those results. |
| Module administration | The availability handler keeps its original validation and exception mapping. The Plugin Manager service still takes its catalog row lock inside its own atomic block, nested under the handler's original atomic scope. The new availability test covers rejecting an unregistered plugin and recording an allowed update. |
| Billing and Notifications | The nested Billing URL include and `IsPlatformAdmin` imports still resolve. Platform Admin's subscription and payment display still use the original serializer. Lifecycle mutations still call `core_events.company_status_changed` with the same company and actor. Recipient resolution, preferences, payloads and email and Channels dispatch remain in Notifications. |
| Transaction, locking and callbacks | The lifecycle lookup and validation still precede the transaction, with the same unlocked lookup. The status and timestamp write precedes event creation inside one atomic block. Module availability keeps its original decorator and the existing Plugin Manager catalog row lock. The rollback test invokes the real event before injecting failure, then verifies the company status and timestamp, notification row and queued commit callbacks roll back together. |
| Cross-module dependencies | The only application import changes are within Platform Admin. Controllers retain the same model, Plugin Manager and permission dependencies. Services still use the Accounts user model and Memberships, Companies, Company Modules and Plugin Manager data. Billing serializers and the Notifications event use the existing interfaces. HRMS, Common and plugin discovery retain their code and registration. |

The Platform Admin route inventory exposes suspend and activate through the existing company-action route. Company closure and separate platform user, role or permission management routes are absent from this app. The refactor preserves the existing route inventory and administrative workflow scope.

#### Checks and deviations

| Check | Observed result |
|---|---|
| Focused baseline | All 28 original Platform Admin tests passed in 74.886 seconds with zero skips. |
| Characterization tests before extraction | All five passed against the original implementation in 11.995 seconds. |
| Focused tests after extraction | `manage.py test --noinput apps.platform_admin` passed all 33 tests in 109.464 seconds with zero skips. Django removed the PostgreSQL test database. |
| Related applications | `manage.py test --noinput apps.accounts apps.companies apps.memberships apps.authorization apps.plugin_manager apps.company_modules apps.billing apps.notifications` passed all 341 tests in 834.546 seconds with zero skips. |
| Full backend suite | Plain `manage.py test --noinput` passed all 395 tests in 1368.067 seconds with zero skips. |
| Django system and migration checks | `manage.py check` reported zero issues. `manage.py makemigrations --check --dry-run` reported no changes. |
| Source and query comparison | Six controllers match structurally. The lifecycle and installed-company controllers match after inlining the two extractions. The three original service and query functions match structurally. The installed-company repository compiled to the same PostgreSQL SQL and parameters, with matching lazy evaluation. |
| Discovery and execution comparison | Plain discovery found 390 original IDs before and 395 unique IDs after. The five additions are in Platform Admin, and the original 65 HRMS, 96 Authorization, 32 Notifications and 24 Billing IDs remain in the suite. Each focused, related and full test log lists every expected ID exactly once. |
| API, plugin and background contracts | The Phase 9 baseline matched the Phase 8 final snapshot. After extraction, all 100 ordered REST routes matched their names, methods, authentication and permission classes and permission maps. The `ws/notifications/` route and consumer, both plugin manifests and entry points, Django app labels, all five Celery task registrations and their signatures and retry settings, and the five-minute HRMS Beat entry matched. |
| Isolated imports | 218 modules passed in fresh Django interpreters, including 14 Platform Admin modules and five Common modules. |
| Git working tree | `git diff --check` passed. The branch remains `feat/real-time` at `ab0d5b5`. Phase 9 source and tests are limited to Platform Admin, with the prior implementation and planning work preserved in the working tree. Phase 9 changes are uncommitted. |

Phase 9 followed the approved source mapping. Common remained intact by design. The characterization tests increase discovery by five. The source comparison also found the pre-existing success text `Company suspendd successfully.`; Phase 9 preserved it for API compatibility and records it separately from the source move. The existing defect register, including P9 and P16, remains in the [architecture audit](01-current-architecture-audit.md).

Phase 9 verified background and WebSocket contracts through snapshots and the backend suite. Live Redis, deployed Celery workers and Beat, external SMTP, Razorpay and browser integration were outside this validation. Phase 9 was approved and Phase 10 was authorized.

### Phase 10 validation results

The approved mapping moved 91 frontend files. The source comparison resolved all 247 local import references to the same logical files and found no cycles. TypeScript and the production build passed in every batch. Oxlint matched the baseline with 33 warnings and zero errors. The production output, including CSS, matched byte for byte. Django passed all 395 tests with zero skips, reported no system issues or schema changes, and matched all 100 ordered REST routes and both plugin registrations.

See the [Phase 10 completion report](07-phase-10-frontend-completion.md) for the complete layouts, move inventory, frontend contracts and browser coverage. Phase 10 was subsequently approved. See [Phase 11 final verification](08-final-architecture-verification.md).

## 4. Gaps to close before moving risky code

Existing tests do not cover some code that the plan extracts. Add these tests first, against the current code, and keep them unchanged during the move:

| Phase | Test | Why |
|---|---|---|
| 4 | Invitation validate and revoke: an expired invitation returns 400 **and** is stored as `expired` | Completed before extraction. Both tests passed before and after the move. |
| 6 | Checkout validation: free module, unavailable module, missing price and zero price return the same 400 bodies | Five tests were added to `test_pricing.py` before extraction, including the billing-admin guard check. |
| 8 | Mixed HR and team dashboard totals and balance-list materialization around a company-local leave-year boundary | Both tests passed before extraction. |
| 9 | Repeated activation, company lifecycle rollback, administrative access and module availability | Five characterization tests passed before extraction. |

## 5. Regression checklist

Run manually after Phases 6, 8, 10 and 11, with the API, Redis, a Celery worker, Beat and the frontend running. Use Razorpay **test** keys and test accounts only.

| Area | Steps |
|---|---|
| Accounts | Register, verify email, log in, refresh the page, log out, reset password, Google login and account linking |
| Companies | Set up a company, finish onboarding, edit the profile, switch between two companies |
| Members | Invite, resend, revoke, accept as a new and as an existing user, suspend, reactivate, remove |
| Roles | Create, edit and delete a role; change permissions and see another open session update |
| Modules | Install, disable, enable and uninstall; the menu follows |
| Billing | Buy a paid module, close the checkout window, renew, cancel; send the same webhook twice |
| Notifications | Bell and list update live; preferences are respected; a second company's notifications stay separate |
| HRMS | Employee create and link, check-in and out, correction, automatic check-out, leave request, approve, reject, cancel, holiday, dashboard per role |
| Platform Admin | Overview, company suspend and activate, module availability, pricing |
| UI | Compare every screen with the pre-refactoring build at desktop and mobile width |

## 6. Security checks

| ID | Check | Method |
|---|---|---|
| S1 | Every endpoint keeps its authentication and permission checks | V5 plus a side-by-side review of `get_permissions()` and in-method checks |
| S2 | No query loses its tenant filter | Review every repository function; run the cross-company tests |
| S3 | Suspended members are blocked | Tests for `membership_suspended` and a search confirming all callers import `HasActiveCompany` from `permissions.company_access` |
| S4 | The webhook still verifies the signature on the raw body before processing and stays CSRF-exempt | Billing tests; review of `controllers/webhooks.py` |
| S5 | CSRF protection on cookie endpoints is unchanged | Compare the `csrf_protect` and `csrf_exempt` decorators before and after |
| S6 | Refresh cookie settings, rotation and blacklist are unchanged | `auth_cookies.py` and `token_refresh.py` serializer show no diff |
| S7 | WebSocket tickets still expire and respect the company | Existing WebSocket tests |
| S8 | Locks and transactions are unchanged | V7 and the concurrency tests |
| S9 | No secret enters the repository | Review of the diff; `.env` files stay ignored |

`manage.py check --deploy` reports five warnings today (HSTS, SSL redirect, session cookie, CSRF cookie, `DEBUG`). They concern deployment settings and are outside this refactoring.

## 7. Architectural validation

Run at the end of Phase 11 from `backend/`. Each search must print nothing, except where noted.

```bash
# Old modules are gone
grep -rnE "apps\.[a-z_]+\.(views|gateways|selection_|management_(views|serializers))" apps config ../plugins --include=*.py
# No module imports another module's controllers (tests excluded; own urls.py files are expected)
grep -rnE "from apps\.[a-z_]+\.controllers" apps ../plugins --include=*.py | grep -vE "urls\.py|tests?/|tests\.py"
# Services and repositories do not import controllers or build responses
grep -rnE "controllers|rest_framework\.response" apps/*/services* apps/*/repositories.py ../plugins/hrms/src/pulse_plugin_hrms/{services,repositories.py}
# Repositories do not open transactions
grep -rn "atomic" apps/*/repositories.py ../plugins/hrms/src/pulse_plugin_hrms/repositories.py
# The SDK does not depend on Django or the application
grep -rnE "import (django|apps)|from (django|apps)" ../packages/pulse-plugin-sdk/src --include=*.py
# Shared frontend code does not import features
grep -rnE "features/|app/" ../frontend/src/shared
# Features do not import another feature's pages (expected: the HRMS dashboard in DashboardPage)
grep -rnE "\.\./[a-z-]+/pages/" ../frontend/src/features
```

Also confirm by review that there are no empty folders, no re-exporting `__init__.py` files, no repository function that wraps a single ORM call, and no new dependency.

## Phase 11 execution record

All 395 final test IDs executed exactly once. The system and migration checks, model state, original REST and plugin contracts, deployment warning parity, import verification, frontend checks and asset comparison are documented in [Phase 11 final verification](08-final-architecture-verification.md). The report records the browser and background integration scope and the deferred checkpoint.

## 8. Final acceptance criteria

1. V1 to V8 pass. The test total matches section 3, including the Phase 1 baseline and subsequent characterization tests. No test fails.
2. The contract snapshot is identical.
3. No migration file was added or changed, and no dependency or lock file changed.
4. The built CSS is byte-identical and the regression checklist shows no visual or functional difference.
5. All security checks in section 6 pass.
6. All architectural checks in section 7 pass.
7. Every move follows [03](03-file-migration-mapping.md); deviations are recorded there.
8. Test changes are limited to file moves, imports, patch and logger strings, and the new tests from section 4. No assertion was weakened.
9. The SDK and the Project Management plugin show no diff.
10. Each phase is a separate, reviewed change that can be reverted.
