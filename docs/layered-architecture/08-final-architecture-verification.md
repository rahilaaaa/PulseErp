# Phase 11 — Final Architecture Verification

Phase 11 is complete for the authorized architectural scope. All 11 implementation phases are complete. **100% (11 of 11 architectural phases).** The verification made no application or test edits. The branch is `feat/real-time` at `ab0d5b5`. Recommend final architectural acceptance. Production deployment remains blocked by the existing readiness issues below. The Git checkpoint awaits separate approval.

## Objectives and final architecture

Pulse remains a modular monolith. One Django deployment owns the transaction boundaries and application modules, the React client composes features, and the existing plugins register against SDK API 1.0. The final comparison covered business behavior, URL contracts, schema, tenant access, real-time notifications, the task registry and generated frontend assets.

| Backend area | Verified organization |
|---|---|
| Accounts | Controllers own HTTP and cookie orchestration. Services retain authentication, registration and reset behavior. Google and mail adapters are in integrations. |
| Companies | Profile and onboarding controllers delegate setup and completion to services. Role provisioning and company creation remain under the original lock and transaction. |
| Memberships | Context, selection and management controllers use feature serializers, member and token services, and a tenant-aware repository. |
| Authorization | Role and permission controllers use access policies, registration, provisioning, role services and named permission queries. |
| Invitations | Management and acceptance controllers use tenant-scoped queries, a token-lock repository, services and the email adapter. |
| Plugin Manager | Discovery, validation, registry, bootstrap and synchronization retain their original separate files. |
| Company Modules | A single controller module, catalog and lifecycle services, named queries and stable entitlement permission classes. |
| Billing | Pricing, subscriptions, payments and webhook controllers use existing services, the billing guard and Razorpay integration. ORM and savepoint behavior stay in the owning services. |
| Notifications | Feed and preferences controllers use existing notifications and selectors. Channels, ticket handling, task dispatch and event definitions retain their original entry points. |
| Platform Admin | Controller packages own HTTP and permission maps. Transition services and repositories retain explicit platform-wide scope. |
| Common | Original Django app and stub files are retained under D4. |

The frontend entry point composes routing and the Auth, Permission and Notification providers. `app/` owns composition and routes, `features/` contains ten business areas, and `shared/` owns the single Axios client, shared UI controls and session utility. The Phase 10 comparison re-ran from source against the original commit. All 95 source files are present, all 91 destinations are mapped, and only relative import specifiers differ. The 39 route entries and 247 resolved local edges match. There is no TanStack Query integration in the existing package or source.

HRMS and Project Management both register through `pulse.plugins`, with matching manifests, entry points, permissions, labels and an empty discovery-error list. HRMS retains feature-specific HTTP, services, serializers and queries. Project Management and the SDK match the original source. The SDK has no Django, application or plugin import.

## Dependency and migration audit

Controller → service → repository → model is the normal backend direction. Repositories hold named queries and do not start transactions. Framework URLs, task discovery, ASGI, and model and migration modules retain their stable paths. The source scan found zero stale imports, cross-app controller or serializer imports, service-to-controller imports, transaction-opening repositories, or layer re-exports. The import-time graph is acyclic across 225 application, plugin, SDK and configuration modules. V6 independently passed **218/218** fresh Django imports using the approved import corpus. The intentional lazy imports remain. The source directory check found 0 empty application folders. The frontend graph is acyclic, Shared has no feature dependency, and Dashboard’s HRMS page embedding is the documented exception.

All 167 mapping rows were reconciled. All 131 original paths deleted from the working-tree paths have an accounted-for destination or extraction. Every explicit mapped Python destination was found except the intentionally deferred HRMS test relocation, which is satisfied by retention under Company Modules. D1 allows a single file where responsibility fits. D2 and D7 are the discovery marker and permission-seed fixture. D3 retains nine HRMS test files. D4 retains Common. D5 retains the named unused paths and pre-existing generated files. D6 defers defects. Phase 10’s mapping required 91 frontend moves, one more than the roadmap estimate. The file-level reconciliation and complete final trees follow at the end.

The approved query deduplications remain in the role, membership and invitation repositories. The audit does not find new frameworks, dependencies, generic repository classes, provider instances, Axios instances or layer re-export packages. Existing large frontend components and single-file layers were intentionally retained.

## Original-to-final test inventory and execution

The original default discovery found 275 tests. Enabling the previously omitted authorization package marker in the temporary original copy found 371 original IDs, including all 96 authorization tests. This was inventory-only. The final suite kept all 371 cases after the documented Accounts and Notifications relocations, with 24 approved characterization additions. A comparison of the original test bodies and fixture helpers found only approved import and patch-path changes and D7’s permission seeding. No assertion was weakened. The execution log contains every final ID exactly once and agrees with the Phase 10 discovery snapshot.

| Phase | Discovered or passed | Change |
|---|---:|---|
| 1 | 378 | 371 original tests plus seven setup characterizations |
| 2 | 378 | Accounts layer moves |
| 3 | 379 | One setup rollback test |
| 4 | 381 | Two invitation expiration tests |
| 5 | 381 | Company Modules split and Plugin Manager verification |
| 6 | 386 | Five Billing checks |
| 7 | 388 | Two notification dispatch checks |
| 8 | 390 | Two HRMS characterization checks. All 63 original HRMS cases retained |
| 9 | 395 | Five Platform Admin checks |
| 10 | 395 | Frontend moves and backend compatibility |
| 11 | 395 | Final verification only |

| Django area | Executed |
|---|---:|
| accounts | 31 |
| authorization | 96 |
| billing | 24 |
| companies | 8 |
| company_modules | 117 |
| invitations | 21 |
| memberships | 25 |
| notifications | 32 |
| platform_admin | 33 |
| plugin_manager | 8 |

HRMS totals 65 cases under Company Modules. The full regression passed **395/395** with zero failures, zero errors and zero skips. The sequential test command used `--noinput --verbosity 2` to capture identities and took 1520.326 seconds. PostgreSQL had about 20.09 GiB free before the run. The default test target did not exist at preflight, and Django removed the new test database after the suite.

## Contracts, database and security

- **Backend API.** All 100 ordered REST routes match the original commit and Phase 10. The snapshot includes URL names, methods, view names, authentication and permission classes, and declared permission maps. Request and response behavior, status codes, tenant denial and error text were cross-checked with preserved source and existing characterization tests. Dynamic behaviors beyond those exercised are not inferred solely from route equality.
- **Frontend API and UI.** Every source body matches after adapting relative imports. API URLs, methods, headers, token behavior, request construction, callbacks, markup, CSS and asset references are identical in source. Provider order and scope, refresh coalescing, notification retry and fallback behavior remain unchanged. TypeScript no-emit and project builds passed. Oxlint matched all 33 existing diagnostics with zero errors. Vite passed with the same large-chunk advisory. There is no existing automated frontend test command.
- **Data model.** All 62 model and migration paths match the original after checkout line-ending normalization. The serialized 41 Django model states match byte for byte, including tables, fields, options and constraints. App labels match. System check passed and `makemigrations --check --dry-run` found no changes. Migrations ran only on newly created disposable databases.
- **Transactions.** Production-source markers match at 68 atomic boundaries and seven commit callbacks. Row-lock references went from 57 to 55 because three identical invitation token queries became one named repository query. Pre/post phase comparisons and final PostgreSQL tests cover immediate lock evaluation, savepoints, invitation expiration after commit, HRMS leave races and rollback suppression.
- **Tenant and security controls.** The review included JWT and CSRF decorators, refresh cookie and token rotation, active and suspended membership, role guards, Platform Admin and Super Admin, installed-module entitlements, tenant-scoped repositories, HRMS access, notification owner scope and payment signature verification before processing. Representative denial tests passed in the final suite. The canonical active-company permission is used by callers. The deferred older guard has no callers. 14 security-sensitive modules and 7 cookie, CSRF and webhook controller class bodies match the original. No added or modified source produced a credential marker in a targeted scan, and environment files remain ignored. This is source and behavior verification within the tested cases.
- **Deployment warnings.** The original and final checks report exactly security.W004, W008, W012, W016 and W018. These correspond to existing HSTS, HTTPS redirect, session and CSRF cookie transport, and DEBUG settings. No new deployment warning appeared. They remain production blockers rather than architectural regressions.

| Production artifact | SHA-256 unchanged from Phase 10 baseline |
|---|---|
| assets/index-CstdFcAO.js | 7d6d5015181ab5ba9795e7e4df4bbe345d9ff25081efb71912d6851ee3e35aea |
| assets/index-DjakK7Bv.css | 00edf7ce068cd86310b62907e47be715ae1610b1eaa0a461c3d877c6b1396356 |
| favicon.svg | 61bc9a161de58248288e6905425d7180f0624c2865007b97d763fdac12043a66 |
| icons.svg | b45fa506195cfcdef406ba9f0c77b36ddc1a7c224040926ec70abc2fdea7b93a |
| index.html | fc13349b403b710c782c3354f6b930a60fa637ec1953a11eab45f4f0a8781d3c |

## Browser and integration evidence

Phase 10 tested mocked interactions before and after the relocation. Its account, workspace and enabled HRMS evidence is in [07](07-phase-10-frontend-completion.md). Phase 11 kept the normal production build comparison separate from the temporary integration build.

Fresh Chrome against the actual Daphne ASGI application completed 20 of 20 representative checks. These results use real application APIs and a disposable PostgreSQL database. Chrome recorded 0 JavaScript runtime exceptions and 7 successful WebSocket handshakes. The build used a same-origin API URL in temporary output. External browser requests were intercepted. Email used Django’s local in-memory outbox, and the channel layer used memory.

| Actual browser or HTTP scenario | Result | Evidence |
|---|---|---|
| Unauthenticated protected-route redirect | Passed | /login |
| UI registration with captured email backend | Passed | HTTP 201 and registration-success route |
| Owner UI login and company selection | Passed | Real login and scoped dashboard |
| Authenticated WebSocket handshake | Passed | HTTP 101 using a real signed notification ticket |
| Dashboard refresh restores the company session | Passed | HTTP 200 refresh and same company |
| Notification feed and company isolation | Passed | Company notification rendered; other company hidden |
| Browser receives a real read-state WebSocket event | Passed | Read-state frame received from Daphne and Channels |
| Role management UI | Passed | /roles |
| Members UI | Passed | /users |
| Module management UI | Passed | /modules |
| HRMS employee directory | Passed | /hrms/employees |
| HRMS leave page | Passed | /hrms/leave |
| HRMS attendance page | Passed | /hrms/attendance |
| Cross-tenant access and non-admin permission checks | Passed | Foreign company denied, own company allowed, role and Platform Admin denied |
| Real onboarding API | Passed | Company configured, selected and completed using real API responses |
| HRMS attendance mutations | Passed | Real check-in and check-out succeeded |
| Invitation creation and listing through the API | Passed | Invitation persisted in the correct tenant and used the local email sink |
| HRMS leave submission and approval via the API | Passed | Employee request and manager approval returned successful responses |
| UI logout and protected-route behavior | Passed | Confirmed UI logout and fresh protected-route redirect |
| Platform Admin UI | Passed | Platform Admin overview and actual company list |

**External integrations — Not Verified.** This phase did not exercise live Redis, deployed Celery/Beat, Google OAuth, SMTP delivery, or Razorpay checkout and payments. Frontend or browser steps outside the table rely on characterization tests or the earlier mock evidence. The checks are representative rather than a screen-by-screen desktop/mobile review. No real payments or emails were sent.

**WebSocket and background contracts.** The ordered comparison preserved `ws/notifications/`, the notification consumer, the owner/company and platform groups, ticket authentication and lifetime, task arguments, retry options and discovery. The existing ASGI tests exercise ticket denial and active-company scope. Five Celery task names match, including `apps.notifications.tasks.send_notification_email`. Beat still schedules `pulse_plugin_hrms.tasks.auto_checkout_open_sessions` every five minutes. Source and final tests preserve the push-before-email ordering after commit. Phase 8’s successful isolated Beat/worker run used a memory broker and really closed a PostgreSQL attendance record at company-local midnight. Phase 11’s registered eager task check was exercised on the disposable database. Eager execution and memory transport do not validate live Redis.

## Acceptance classification

| Criterion | Result | Evidence or limit |
|---|---|---|
| V1–V8 and complete test inventory | Passed | 395 exact execution IDs, matching system/schema/contract/build checks and 218 isolated imports |
| Original API, plugin and task contracts | Passed | Ordered 100 REST routes and exact runtime snapshot |
| Schema, model state and dependency integrity | Passed | No new migrations or manifest changes, 41 matching runtime model states |
| CSS, frontend imports and sampled behavior | Passed | Five byte-identical artifacts and Phase 10 paired browser evidence |
| Security and tenant behavior within tested scope | Passed | Unchanged security policy and warnings, repository review and passing denial cases |
| Architecture and mapping compliance | Passed | No new cycles or forbidden dependencies, 131 accounted-for deletions |
| Original test assertion preservation and approved deviations | Passed | 371 retained, 24 approved additions, two local import changes and D7 review |
| SDK and Project Management compatibility | Passed | Byte-equivalent source after checkout normalization and matching discovery |
| Every external provider, rollout workflow and screen/viewport | Not Verified | Isolated and mocked evidence does not establish live provider or exhaustive UX behavior |
| Independent Git checkpoint and demonstrated phase revertability | Not Verified | Phase reviews are documented, but the combined unstaged working tree has no independently revertible Git checkpoints. The requested checkpoint is deferred until approval. |

All listed actual-browser and direct HTTP checks completed.

## Existing defects and production readiness

The defects below existed before the architectural changes. Severity and readiness implications are review judgments, not application changes. P1 and P2 were resolved through the approved discovery and fixture work. No new regression was found by the static and automated comparisons.

| ID | Description | Pre-existing | Severity | Status | Separate remediation | Production impact |
|---|---|---|---|---|---|---|
| P1 | Authorization default discovery missed 96 tests | Yes | Medium | Resolved in Phase 1 | Keep the package marker and test inventory gate | No |
| P2 | Five authorization tests had incomplete seeded fixtures | Yes | Medium | Resolved in Phase 1 under D7 | Keep core permission seeding in the fixture | No |
| P3 | Subscription expiry requires an unscheduled manual command | Yes | High | Open | Design and test an idempotent operational expiry schedule | Yes for automated subscription expiry |
| P4 | Renewal and payment-order paths handle missing gateway configuration differently | Yes | Medium | Open | Align failure handling and test renewal without provider configuration | Conditional for paid rollout |
| P5 | The payment provider call runs while database locks are held | Yes | Medium | Open | Review provider timeouts and transaction boundaries in a separate change | Conditional under paid traffic |
| P6 | Some notification permissions are absent from the core seed | Yes | Medium | Open | Reconcile the event catalog against seeded roles and test non-owner audiences | Conditional for affected notification workflows |
| P7 | A leap-day leave-year start has an unguarded date path | Yes | Medium | Open | Agree on non-leap-year semantics and add boundary coverage | Conditional for affected HR configurations |
| P8 | The leave-decision balance check warrants domain review | Yes | Unrated | Open review item | Confirm balance semantics with a targeted characterization test | Undetermined |
| P9 | Platform company and subscription lists issue per-row queries | Yes | Low | Open | Measure query counts and optimize without changing responses | Conditional at scale |
| P10 | Google auth is absent from the UTF-16 backend requirements manifest | Yes | High | Open | Validate a clean install with a corrected, reproducible dependency manifest | Yes for clean deployment confidence |
| P11 | Local security defaults trigger five deployment warnings | Yes | High | Open | Set production-specific debug, HTTPS, HSTS and secure-cookie policy | Yes |
| P12 | Generated bytecode, Beat state and package metadata are tracked | Yes | Low | Deferred under D5 | Remove generated files in an approved maintenance checkpoint | No architectural block |
| P13 | HRMS email template package data is undocumented in build metadata | Yes | Medium | Open | Build and inspect a wheel and test rendering from the installed artifact | Conditional for wheel-based delivery |
| P14 | Frontend onboarding step type omits workspace_setup | Yes | Low | Open | Align the type with characterized server output | No architectural block |
| P15 | Unused code and duplicate legacy tenant guard remain | Yes | Low | Deferred under D5 | Remove proven dead code and the unused guard in separate cleanup | No architectural block |
| P16 | Signed capture webhook can fail module installation with payment and subscription state out of sync | Yes | High | Open, previously reproduced | Define an atomic or recoverable activation outcome and characterize retries | Yes for paid activation |
| API text | Existing response spelling and wording remain public contract | Yes | Low | Preserved | Consider an explicitly approved API compatibility change | No |
| Frontend lint | 33 pre-existing React and hook diagnostics | Yes | Low | Preserved | Handle in focused frontend maintenance | No architectural block |

Production readiness is **not established**. The existing deployment defaults, clean-install risk, unscheduled subscription expiry and P16 require separate review before deployment or paid operation. Live provider and production queue verification remains outstanding. The production decision is separate from the architectural findings.

## Working tree and checkpoint procedure

No Phase 11 application file changed. Before adding this report, the tree showed 131 deleted source paths, 44 modified paths and 193 untracked paths, including 186 new application destinations and seven architecture documents. This report adds one document. Git diff check passed, and the index remains untouched. The generated files already tracked at the original commit remain under D5. No new database file or credential marker was found. Prior work remains on the original HEAD.

Suggested commit message:

~~~text
refactor: organize Pulse backend layers and frontend features
~~~

After explicit approval, review the final manifest and diff including untracked destinations, agree the checkpoint granularity, stage only the approved paths, and verify the staged migration pairs, working-tree exclusions and secret scan before committing. Independently reversible phase commits are a separate historical checkpoint decision because the current work was left unstaged in one tree. Separate production remediation and live test-provider verification can be planned after acceptance.

## Appendix A — Complete final application and documentation tree

<details>
<summary>Tracked and untracked project files</summary>

Includes original tracked build metadata retained under D5. Ignored local dependencies, environment files, caches and disposable verification artifacts are outside this inventory.

~~~text
Pulse/
  backend/
    apps/
      __pycache__/
        __init__.cpython-314.pyc
      accounts/
        controllers/
          __init__.py
          csrf.py
          email_verification.py
          google_login.py
          login.py
          logout.py
          password_reset.py
          profile.py
          registration.py
          token_refresh.py
        integrations/
          __init__.py
          email_sender.py
          google_auth.py
          password_reset_email.py
        migrations/
          0001_initial.py
          0002_emailverification.py
          0003_passwordresettoken.py
          0004_socialaccount.py
          __init__.py
        serializers/
          __init__.py
          google_login.py
          login.py
          password_reset.py
          profile.py
          registration.py
          token_refresh.py
        services/
          __init__.py
          auth_cookies.py
          email_verification.py
          google_account.py
          password_reset.py
          registration.py
        tests/
          __init__.py
          test_google_account.py
          test_google_login_api.py
        __init__.py
        admin.py
        apps.py
        models.py
        urls.py
        views.py
      authorization/
        controllers/
          __init__.py
          permissions.py
          roles.py
        management/
          commands/
            __init__.py
            seed_core_permissions.py
            sync_plugin_permissions.py
            sync_system_role_permissions.py
          __init__.py
        migrations/
          0001_initial.py
          0002_migrate_legacy_roles.py
          0003_remove_legacy_system_roles.py
          0004_normalize_hrms_permissions.py
          0005_remove_leave_decide_from_department_manager.py
          __init__.py
        services/
          __init__.py
          membership_roles.py
          permission_registration.py
          provisioning.py
          roles.py
        tests/
          __init__.py
          test_access.py
          test_drf_permissions.py
          test_hrms_permissions.py
          test_membership_role_services.py
          test_module_permission_visibility.py
          test_permission_registration.py
          test_plugin_permission_sync.py
          test_role_api.py
          test_role_permission_services.py
          test_role_serializers.py
        __init__.py
        access.py
        admin.py
        apps.py
        catalog.py
        models.py
        permissions.py
        repositories.py
        serializers.py
        urls.py
      billing/
        controllers/
          __init__.py
          payments.py
          pricing.py
          subscriptions.py
          webhooks.py
        integrations/
          __init__.py
          razorpay.py
        management/
          commands/
            __init__.py
            expire_subscriptions.py
          __init__.py
        migrations/
          0001_initial.py
          0002_companymodulesubscription_subscriptionpayment_and_more.py
          0003_razorpaywebhookevent.py
          0004_remove_subscriptionpayment_payment_sub_status_idx_and_more.py
          0005_subscriptionnotification.py
          __init__.py
        services/
          __init__.py
          entitlements.py
          notifications.py
          payments.py
          pricing.py
          subscriptions.py
          webhooks.py
        tests/
          __init__.py
          test_entitlements.py
          test_payments.py
          test_pricing.py
          test_webhooks.py
        __init__.py
        admin.py
        apps.py
        models.py
        permissions.py
        serializers.py
        urls.py
      common/
        migrations/
          __init__.py
        __init__.py
        admin.py
        apps.py
        models.py
        tests.py
        views.py
      companies/
        controllers/
          __init__.py
          onboarding.py
          profile.py
        migrations/
          0001_initial.py
          0002_company_address_line_1_company_address_line_2_and_more.py
          0003_company_company_size.py
          0004_company_timezone.py
          __init__.py
        serializers/
          __init__.py
          company.py
          onboarding.py
        __init__.py
        admin.py
        apps.py
        models.py
        permissions.py
        services.py
        tests.py
        urls.py
      company_modules/
        migrations/
          0001_initial.py
          0002_alter_companymodule_module_key_and_more.py
          0003_companymodule_is_enabled_and_more.py
          0004_companymodule_entitlement_expires_at_and_more.py
          __init__.py
        services/
          __init__.py
          catalog.py
          lifecycle.py
        tests/
          __init__.py
          test_api.py
          test_hrms_attendance.py
          test_hrms_auto_checkout.py
          test_hrms_dashboard_integration.py
          test_hrms_employee_edit.py
          test_hrms_employee_management.py
          test_hrms_leave_approval_flow.py
          test_hrms_leave_concurrency.py
          test_hrms_leave_management.py
          test_hrms_notifications.py
          test_plugin_access.py
          test_services.py
        __init__.py
        admin.py
        apps.py
        controllers.py
        models.py
        permissions.py
        repositories.py
        serializers.py
        urls.py
      invitations/
        controllers/
          __init__.py
          acceptance.py
          management.py
        migrations/
          0001_initial.py
          0002_invitation_last_sent_at_invitation_resend_count.py
          0003_invitationresendattempt.py
          0004_invitationrole.py
          __init__.py
        services/
          __init__.py
          acceptance.py
          management.py
          tokens.py
        __init__.py
        admin.py
        apps.py
        integrations.py
        models.py
        permissions.py
        repositories.py
        serializers.py
        tests.py
        urls.py
      memberships/
        controllers/
          __init__.py
          context.py
          management.py
          selection.py
        migrations/
          0001_initial.py
          0002_alter_companymembership_status.py
          0003_alter_companymembership_joined_at.py
          0004_membershiprole.py
          __init__.py
        permissions/
          __init__.py
          company_access.py
          company_management.py
        serializers/
          __init__.py
          context.py
          management.py
          selection.py
        services/
          __init__.py
          access_tokens.py
          members.py
        __init__.py
        admin.py
        apps.py
        models.py
        repositories.py
        tests.py
        urls.py
      notifications/
        controllers/
          __init__.py
          feed.py
          preferences.py
        migrations/
          0001_initial.py
          __init__.py
        tests/
          __init__.py
          test_core_events.py
          test_notifications.py
        __init__.py
        admin.py
        apps.py
        consumers.py
        core_events.py
        events.py
        models.py
        realtime.py
        serializers.py
        services.py
        tasks.py
        urls.py
      platform_admin/
        controllers/
          __init__.py
          companies.py
          modules.py
          overview.py
        migrations/
          __init__.py
        tests/
          __init__.py
          test_companies.py
          test_modules.py
          test_overview.py
          test_permissions.py
        __init__.py
        admin.py
        apps.py
        models.py
        pagination.py
        permissions.py
        repositories.py
        serializers.py
        services.py
        urls.py
      plugin_manager/
        migrations/
          0001_initial.py
          0002_backfill_installed_modules.py
          0003_modulecatalog_requires_subscription.py
          __init__.py
        tests/
          __init__.py
          test_discovery.py
        __init__.py
        apps.py
        bootstrap.py
        discovery.py
        exceptions.py
        models.py
        registry.py
        services.py
        validators.py
      __init__.py
    config/
      __init__.py
      asgi.py
      celery.py
      settings.py
      urls.py
      wsgi.py
    templates/
      emails/
        notification.html
        notification.txt
        password_reset.html
        verify_email.html
    celerybeat-schedule
    manage.py
    requirements.txt
  docs/
    layered-architecture/
      01-current-architecture-audit.md
      02-target-architecture.md
      03-file-migration-mapping.md
      04-dependency-and-risk-analysis.md
      05-implementation-roadmap.md
      06-validation-and-acceptance-plan.md
      07-phase-10-frontend-completion.md
      08-final-architecture-verification.md
  frontend/
    public/
      favicon.svg
      icons.svg
    src/
      app/
        layouts/
          DashboardLayout.tsx
          PlatformAdminLayout.css
          PlatformAdminLayout.tsx
        routes/
          GuestRoute.tsx
          ProtectedPermissionRoute.tsx
          ProtectedPlatformAdminRoute.tsx
          ProtectedRoute.tsx
        styles/
          index.css
          theme.css
        App.css
        App.tsx
      assets/
        hero.png
        react.svg
        vite.svg
      features/
        auth/
          components/
            GoogleAuthSection.tsx
            ProfileDropdown.tsx
          pages/
            ForgotPasswordPage.tsx
            LoginPage.tsx
            ProfilePage.tsx
            RegisterPage.tsx
            RegistrationSuccessPage.tsx
            ResetPasswordPage.tsx
            VerifyEmailPage.tsx
          api.ts
          AuthContext.tsx
          types.ts
        authorization/
          components/
            PermissionGate.tsx
          pages/
            RolesPage.css
            RolesPage.tsx
          api.ts
          PermissionContext.tsx
          types.ts
        billing/
          pages/
            BillingPage.css
            BillingPage.tsx
          api.ts
          types.ts
        companies/
          layouts/
            OnboardingLayout.css
            OnboardingLayout.tsx
          pages/
            CompanyDetailsPage.tsx
            CompanySelectPage.tsx
            CompanySetupPage.tsx
            WorkspaceSetupPage.tsx
          types/
            company.ts
            onboarding.ts
          api.ts
          onboardingRoute.ts
        dashboard/
          pages/
            DashboardPage.tsx
        hrms/
          components/
            EmployeeForm.tsx
          layouts/
            HrmsLayout.css
            HrmsLayout.tsx
          pages/
            AttendancePage.tsx
            EmployeeProfilePage.tsx
            EmployeesPage.css
            EmployeesPage.tsx
            HrAttendancePage.tsx
            HrLeaveApprovalsPage.tsx
            HrLeavePage.tsx
            HrmsDashboardPage.tsx
            LeavePage.tsx
          api.ts
          types.ts
          useLinkedRecord.ts
        members/
          api/
            invitations.ts
            memberships.ts
          pages/
            AcceptInvitationPage.tsx
            UsersPage.tsx
          types/
            invitations.ts
            memberships.ts
        modules/
          pages/
            ModuleLandingPage.tsx
            ModulesPage.tsx
          api.ts
          types.ts
        notifications/
          components/
            NotificationBell.tsx
            NotificationItem.tsx
            Notifications.css
          pages/
            NotificationPreferencesPage.tsx
            NotificationsPage.tsx
          api.ts
          NotificationContext.tsx
          types.ts
          utils.ts
        platform-admin/
          pages/
            BillingPage.css
            BillingPage.tsx
            CompaniesPage.tsx
            CompanyDetailPage.tsx
            ModulesPage.tsx
            OverviewPage.tsx
            PlatformAdminPages.css
          api.ts
          types.ts
      shared/
        api/
          axios.ts
        components/
          ConfirmDialog.tsx
          PasswordInput.tsx
        utils/
          companySession.ts
      main.tsx
    .gitignore
    .oxlintrc.json
    index.html
    package-lock.json
    package.json
    README.md
    tsconfig.app.json
    tsconfig.json
    tsconfig.node.json
    vite.config.ts
  packages/
    pulse-plugin-sdk/
      src/
        pulse_plugin_sdk/
          __init__.py
          contracts.py
        pulse_plugin_sdk.egg-info/
          dependency_links.txt
          PKG-INFO
          SOURCES.txt
          top_level.txt
      pyproject.toml
  plugins/
    hrms/
      src/
        pulse_plugin_hrms/
          controllers/
            __init__.py
            attendance.py
            base.py
            dashboard.py
            employees.py
            leave.py
            organization.py
          migrations/
            0001_initial.py
            0002_attendancerecord_attendancecorrection_and_more.py
            0003_leaverequest_leaverequesthistory_leavetype_and_more.py
            0004_leaverequest_reporting_manager.py
            __init__.py
          serializers/
            __init__.py
            attendance.py
            employees.py
            leave.py
            organization.py
          services/
            __init__.py
            attendance.py
            dashboard.py
            employees.py
            leave.py
            scope.py
          templates/
            pulse_plugin_hrms/
              emails/
                leave_decided.html
                leave_decided.txt
                leave_submitted.html
                leave_submitted.txt
          __init__.py
          apps.py
          models.py
          notifications.py
          permissions.py
          plugin.py
          repositories.py
          tasks.py
          urls.py
        pulse_plugin_hrms.egg-info/
          dependency_links.txt
          entry_points.txt
          PKG-INFO
          requires.txt
          SOURCES.txt
          top_level.txt
      pyproject.toml
    project-management/
      src/
        pulse_plugin_project_management/
          __init__.py
          apps.py
          plugin.py
          urls.py
        pulse_plugin_project_management.egg-info/
          dependency_links.txt
          entry_points.txt
          PKG-INFO
          requires.txt
          SOURCES.txt
          top_level.txt
      pyproject.toml
  .gitignore
  README.md
~~~

</details>

## Appendix B — File migration reconciliation

<details>
<summary>Per-file status and actual destinations</summary>

~~~text
.gitignore | .gitignore | Preserved
README.md | README.md | Preserved
backend/apps/__init__.py | backend/apps/__init__.py | Preserved
backend/apps/__pycache__/__init__.cpython-314.pyc | backend/apps/__pycache__/__init__.cpython-314.pyc | Preserved, D4/D5 retention
backend/apps/accounts/__init__.py | backend/apps/accounts/__init__.py | Preserved
backend/apps/accounts/admin.py | backend/apps/accounts/admin.py | Preserved
backend/apps/accounts/apps.py | backend/apps/accounts/apps.py | Preserved
backend/apps/accounts/migrations/0001_initial.py | backend/apps/accounts/migrations/0001_initial.py | Preserved
backend/apps/accounts/migrations/0002_emailverification.py | backend/apps/accounts/migrations/0002_emailverification.py | Preserved
backend/apps/accounts/migrations/0003_passwordresettoken.py | backend/apps/accounts/migrations/0003_passwordresettoken.py | Preserved
backend/apps/accounts/migrations/0004_socialaccount.py | backend/apps/accounts/migrations/0004_socialaccount.py | Preserved
backend/apps/accounts/migrations/__init__.py | backend/apps/accounts/migrations/__init__.py | Preserved
backend/apps/accounts/models.py | backend/apps/accounts/models.py | Preserved
backend/apps/accounts/serializers/__init__.py | backend/apps/accounts/serializers/__init__.py | Preserved
backend/apps/accounts/serializers/google_login.py | backend/apps/accounts/serializers/google_login.py | Preserved
backend/apps/accounts/serializers/login.py | backend/apps/accounts/serializers/login.py | Preserved
backend/apps/accounts/serializers/profile.py | backend/apps/accounts/serializers/profile.py | Preserved
backend/apps/accounts/serializers/registration.py | backend/apps/accounts/serializers/registration.py | Preserved
backend/apps/accounts/serializers/token_refresh.py | backend/apps/accounts/serializers/token_refresh.py | Preserved
backend/apps/accounts/services/__init__.py | backend/apps/accounts/services/__init__.py | Preserved
backend/apps/accounts/services/auth_cookies.py | backend/apps/accounts/services/auth_cookies.py | Preserved
backend/apps/accounts/services/email_sender.py | backend/apps/accounts/integrations/email_sender.py | Moved
backend/apps/accounts/services/email_verification.py | backend/apps/accounts/services/email_verification.py | Preserved
backend/apps/accounts/services/google_account.py | backend/apps/accounts/services/google_account.py | Preserved
backend/apps/accounts/services/google_auth.py | backend/apps/accounts/integrations/google_auth.py | Moved
backend/apps/accounts/services/password_reset.py | backend/apps/accounts/services/password_reset.py | Preserved
backend/apps/accounts/services/password_reset_email.py | backend/apps/accounts/integrations/password_reset_email.py | Moved
backend/apps/accounts/services/registration.py | backend/apps/accounts/services/registration.py | Preserved
backend/apps/accounts/test_google_login_api.py | backend/apps/accounts/tests/test_google_login_api.py | Moved
backend/apps/accounts/tests.py | backend/apps/accounts/tests/test_google_account.py | Moved
backend/apps/accounts/urls.py | backend/apps/accounts/urls.py | Preserved
backend/apps/accounts/views.py | backend/apps/accounts/views.py | Preserved, D4/D5 retention
backend/apps/accounts/views/__init__.py | backend/apps/accounts/controllers/__init__.py | Moved
backend/apps/accounts/views/csrf.py | backend/apps/accounts/controllers/csrf.py | Moved
backend/apps/accounts/views/email_verification.py | backend/apps/accounts/controllers/email_verification.py | Moved
backend/apps/accounts/views/google_login.py | backend/apps/accounts/controllers/google_login.py | Moved
backend/apps/accounts/views/login.py | backend/apps/accounts/controllers/login.py | Moved
backend/apps/accounts/views/logout.py | backend/apps/accounts/controllers/logout.py | Moved
backend/apps/accounts/views/password_reset.py | backend/apps/accounts/controllers/password_reset.py, backend/apps/accounts/serializers/password_reset.py | Split / extracted
backend/apps/accounts/views/profile.py | backend/apps/accounts/controllers/profile.py | Moved
backend/apps/accounts/views/registration.py | backend/apps/accounts/controllers/registration.py | Moved
backend/apps/accounts/views/token_refresh.py | backend/apps/accounts/controllers/token_refresh.py | Moved
backend/apps/authorization/__init__.py | backend/apps/authorization/__init__.py | Preserved
backend/apps/authorization/access.py | backend/apps/authorization/access.py | Preserved
backend/apps/authorization/admin.py | backend/apps/authorization/admin.py | Preserved
backend/apps/authorization/apps.py | backend/apps/authorization/apps.py | Preserved
backend/apps/authorization/catalog.py | backend/apps/authorization/catalog.py | Preserved
backend/apps/authorization/management/__init__.py | backend/apps/authorization/management/__init__.py | Preserved
backend/apps/authorization/management/commands/__init__.py | backend/apps/authorization/management/commands/__init__.py | Preserved
backend/apps/authorization/management/commands/seed_core_permissions.py | backend/apps/authorization/management/commands/seed_core_permissions.py | Preserved
backend/apps/authorization/management/commands/sync_plugin_permissions.py | backend/apps/authorization/management/commands/sync_plugin_permissions.py | Preserved
backend/apps/authorization/management/commands/sync_system_role_permissions.py | backend/apps/authorization/management/commands/sync_system_role_permissions.py | Preserved
backend/apps/authorization/migrations/0001_initial.py | backend/apps/authorization/migrations/0001_initial.py | Preserved
backend/apps/authorization/migrations/0002_migrate_legacy_roles.py | backend/apps/authorization/migrations/0002_migrate_legacy_roles.py | Preserved
backend/apps/authorization/migrations/0003_remove_legacy_system_roles.py | backend/apps/authorization/migrations/0003_remove_legacy_system_roles.py | Preserved
backend/apps/authorization/migrations/0004_normalize_hrms_permissions.py | backend/apps/authorization/migrations/0004_normalize_hrms_permissions.py | Preserved
backend/apps/authorization/migrations/0005_remove_leave_decide_from_department_manager.py | backend/apps/authorization/migrations/0005_remove_leave_decide_from_department_manager.py | Preserved
backend/apps/authorization/migrations/__init__.py | backend/apps/authorization/migrations/__init__.py | Preserved
backend/apps/authorization/models.py | backend/apps/authorization/models.py | Preserved
backend/apps/authorization/permissions.py | backend/apps/authorization/permissions.py | Preserved
backend/apps/authorization/provisioning.py | backend/apps/authorization/services/provisioning.py | Moved
backend/apps/authorization/serializers.py | backend/apps/authorization/serializers.py | Preserved
backend/apps/authorization/services.py | backend/apps/authorization/services/membership_roles.py, backend/apps/authorization/services/permission_registration.py, backend/apps/authorization/services/roles.py | Split / extracted
backend/apps/authorization/tests/test_access.py | backend/apps/authorization/tests/test_access.py | Preserved
backend/apps/authorization/tests/test_drf_permissions.py | backend/apps/authorization/tests/test_drf_permissions.py | Preserved
backend/apps/authorization/tests/test_hrms_permissions.py | backend/apps/authorization/tests/test_hrms_permissions.py | Preserved
backend/apps/authorization/tests/test_membership_role_services.py | backend/apps/authorization/tests/test_membership_role_services.py | Preserved
backend/apps/authorization/tests/test_module_permission_visibility.py | backend/apps/authorization/tests/test_module_permission_visibility.py | Preserved
backend/apps/authorization/tests/test_permission_registration.py | backend/apps/authorization/tests/test_permission_registration.py | Preserved
backend/apps/authorization/tests/test_plugin_permission_sync.py | backend/apps/authorization/tests/test_plugin_permission_sync.py | Preserved
backend/apps/authorization/tests/test_role_api.py | backend/apps/authorization/tests/test_role_api.py | Preserved
backend/apps/authorization/tests/test_role_permission_services.py | backend/apps/authorization/tests/test_role_permission_services.py | Preserved
backend/apps/authorization/tests/test_role_serializers.py | backend/apps/authorization/tests/test_role_serializers.py | Preserved
backend/apps/authorization/urls.py | backend/apps/authorization/urls.py | Preserved
backend/apps/authorization/views.py | backend/apps/authorization/controllers/permissions.py, backend/apps/authorization/controllers/roles.py, backend/apps/authorization/repositories.py | Split / extracted
backend/apps/billing/__init__.py | backend/apps/billing/__init__.py | Preserved
backend/apps/billing/admin.py | backend/apps/billing/admin.py | Preserved
backend/apps/billing/apps.py | backend/apps/billing/apps.py | Preserved
backend/apps/billing/gateways/__init__.py | backend/apps/billing/integrations/__init__.py | Moved
backend/apps/billing/gateways/razorpay.py | backend/apps/billing/integrations/razorpay.py | Moved
backend/apps/billing/management/__init__.py | backend/apps/billing/management/__init__.py | Preserved
backend/apps/billing/management/commands/__init__.py | backend/apps/billing/management/commands/__init__.py | Preserved
backend/apps/billing/management/commands/expire_subscriptions.py | backend/apps/billing/management/commands/expire_subscriptions.py | Preserved
backend/apps/billing/migrations/0001_initial.py | backend/apps/billing/migrations/0001_initial.py | Preserved
backend/apps/billing/migrations/0002_companymodulesubscription_subscriptionpayment_and_more.py | backend/apps/billing/migrations/0002_companymodulesubscription_subscriptionpayment_and_more.py | Preserved
backend/apps/billing/migrations/0003_razorpaywebhookevent.py | backend/apps/billing/migrations/0003_razorpaywebhookevent.py | Preserved
backend/apps/billing/migrations/0004_remove_subscriptionpayment_payment_sub_status_idx_and_more.py | backend/apps/billing/migrations/0004_remove_subscriptionpayment_payment_sub_status_idx_and_more.py | Preserved
backend/apps/billing/migrations/0005_subscriptionnotification.py | backend/apps/billing/migrations/0005_subscriptionnotification.py | Preserved
backend/apps/billing/migrations/__init__.py | backend/apps/billing/migrations/__init__.py | Preserved
backend/apps/billing/models.py | backend/apps/billing/models.py | Preserved
backend/apps/billing/serializers.py | backend/apps/billing/serializers.py | Preserved
backend/apps/billing/services/__init__.py | backend/apps/billing/services/__init__.py | Preserved
backend/apps/billing/services/entitlements.py | backend/apps/billing/services/entitlements.py | Preserved
backend/apps/billing/services/notifications.py | backend/apps/billing/services/notifications.py | Preserved
backend/apps/billing/services/payments.py | backend/apps/billing/services/payments.py | Preserved
backend/apps/billing/services/pricing.py | backend/apps/billing/services/pricing.py | Preserved path / extracted responsibilities
backend/apps/billing/services/subscriptions.py | backend/apps/billing/services/subscriptions.py | Preserved
backend/apps/billing/services/webhooks.py | backend/apps/billing/services/webhooks.py | Preserved
backend/apps/billing/tests/__init__.py | backend/apps/billing/tests/__init__.py | Preserved
backend/apps/billing/tests/test_entitlements.py | backend/apps/billing/tests/test_entitlements.py | Preserved
backend/apps/billing/tests/test_payments.py | backend/apps/billing/tests/test_payments.py | Preserved
backend/apps/billing/tests/test_pricing.py | backend/apps/billing/tests/test_pricing.py | Preserved
backend/apps/billing/tests/test_webhooks.py | backend/apps/billing/tests/test_webhooks.py | Preserved
backend/apps/billing/urls.py | backend/apps/billing/urls.py | Preserved
backend/apps/billing/views.py | backend/apps/billing/controllers/payments.py, backend/apps/billing/controllers/pricing.py, backend/apps/billing/controllers/subscriptions.py, backend/apps/billing/controllers/webhooks.py, backend/apps/billing/permissions.py, backend/apps/billing/services/pricing.py | Split / extracted
backend/apps/common/__init__.py | backend/apps/common/__init__.py | Preserved, D4/D5 retention
backend/apps/common/admin.py | backend/apps/common/admin.py | Preserved, D4/D5 retention
backend/apps/common/apps.py | backend/apps/common/apps.py | Preserved, D4/D5 retention
backend/apps/common/migrations/__init__.py | backend/apps/common/migrations/__init__.py | Preserved, D4/D5 retention
backend/apps/common/models.py | backend/apps/common/models.py | Preserved, D4/D5 retention
backend/apps/common/tests.py | backend/apps/common/tests.py | Preserved, D4/D5 retention
backend/apps/common/views.py | backend/apps/common/views.py | Preserved, D4/D5 retention
backend/apps/companies/__init__.py | backend/apps/companies/__init__.py | Preserved
backend/apps/companies/admin.py | backend/apps/companies/admin.py | Preserved
backend/apps/companies/apps.py | backend/apps/companies/apps.py | Preserved
backend/apps/companies/migrations/0001_initial.py | backend/apps/companies/migrations/0001_initial.py | Preserved
backend/apps/companies/migrations/0002_company_address_line_1_company_address_line_2_and_more.py | backend/apps/companies/migrations/0002_company_address_line_1_company_address_line_2_and_more.py | Preserved
backend/apps/companies/migrations/0003_company_company_size.py | backend/apps/companies/migrations/0003_company_company_size.py | Preserved
backend/apps/companies/migrations/0004_company_timezone.py | backend/apps/companies/migrations/0004_company_timezone.py | Preserved
backend/apps/companies/migrations/__init__.py | backend/apps/companies/migrations/__init__.py | Preserved
backend/apps/companies/models.py | backend/apps/companies/models.py | Preserved
backend/apps/companies/permissions.py | backend/apps/companies/permissions.py | Preserved
backend/apps/companies/serializers/__init__.py | backend/apps/companies/serializers/__init__.py | Preserved
backend/apps/companies/serializers/company.py | backend/apps/companies/serializers/company.py | Preserved
backend/apps/companies/serializers/onboarding.py | backend/apps/companies/serializers/onboarding.py | Preserved
backend/apps/companies/services.py | backend/apps/companies/services.py | Preserved path / extracted responsibilities
backend/apps/companies/tests.py | backend/apps/companies/tests.py | Preserved
backend/apps/companies/urls.py | backend/apps/companies/urls.py | Preserved
backend/apps/companies/views.py | backend/apps/companies/controllers/onboarding.py, backend/apps/companies/controllers/profile.py, backend/apps/companies/services.py | Split / extracted
backend/apps/company_modules/__init__.py | backend/apps/company_modules/__init__.py | Preserved
backend/apps/company_modules/admin.py | backend/apps/company_modules/admin.py | Preserved
backend/apps/company_modules/apps.py | backend/apps/company_modules/apps.py | Preserved
backend/apps/company_modules/migrations/0001_initial.py | backend/apps/company_modules/migrations/0001_initial.py | Preserved
backend/apps/company_modules/migrations/0002_alter_companymodule_module_key_and_more.py | backend/apps/company_modules/migrations/0002_alter_companymodule_module_key_and_more.py | Preserved
backend/apps/company_modules/migrations/0003_companymodule_is_enabled_and_more.py | backend/apps/company_modules/migrations/0003_companymodule_is_enabled_and_more.py | Preserved
backend/apps/company_modules/migrations/0004_companymodule_entitlement_expires_at_and_more.py | backend/apps/company_modules/migrations/0004_companymodule_entitlement_expires_at_and_more.py | Preserved
backend/apps/company_modules/migrations/__init__.py | backend/apps/company_modules/migrations/__init__.py | Preserved
backend/apps/company_modules/models.py | backend/apps/company_modules/models.py | Preserved
backend/apps/company_modules/permissions.py | backend/apps/company_modules/permissions.py | Preserved
backend/apps/company_modules/serializers.py | backend/apps/company_modules/serializers.py | Preserved
backend/apps/company_modules/services.py | backend/apps/company_modules/repositories.py, backend/apps/company_modules/services/catalog.py, backend/apps/company_modules/services/lifecycle.py | Split / extracted
backend/apps/company_modules/tests/__init__.py | backend/apps/company_modules/tests/__init__.py | Preserved
backend/apps/company_modules/tests/test_api.py | backend/apps/company_modules/tests/test_api.py | Preserved
backend/apps/company_modules/tests/test_hrms_attendance.py | backend/apps/company_modules/tests/test_hrms_attendance.py | Intentionally deferred (D3), original module retained
backend/apps/company_modules/tests/test_hrms_auto_checkout.py | backend/apps/company_modules/tests/test_hrms_auto_checkout.py | Intentionally deferred (D3), original module retained
backend/apps/company_modules/tests/test_hrms_dashboard_integration.py | backend/apps/company_modules/tests/test_hrms_dashboard_integration.py | Intentionally deferred (D3), original module retained
backend/apps/company_modules/tests/test_hrms_employee_edit.py | backend/apps/company_modules/tests/test_hrms_employee_edit.py | Intentionally deferred (D3), original module retained
backend/apps/company_modules/tests/test_hrms_employee_management.py | backend/apps/company_modules/tests/test_hrms_employee_management.py | Intentionally deferred (D3), original module retained
backend/apps/company_modules/tests/test_hrms_leave_approval_flow.py | backend/apps/company_modules/tests/test_hrms_leave_approval_flow.py | Intentionally deferred (D3), original module retained
backend/apps/company_modules/tests/test_hrms_leave_concurrency.py | backend/apps/company_modules/tests/test_hrms_leave_concurrency.py | Intentionally deferred (D3), original module retained
backend/apps/company_modules/tests/test_hrms_leave_management.py | backend/apps/company_modules/tests/test_hrms_leave_management.py | Intentionally deferred (D3), original module retained
backend/apps/company_modules/tests/test_hrms_notifications.py | backend/apps/company_modules/tests/test_hrms_notifications.py | Intentionally deferred (D3), original module retained
backend/apps/company_modules/tests/test_plugin_access.py | backend/apps/company_modules/tests/test_plugin_access.py | Preserved
backend/apps/company_modules/tests/test_services.py | backend/apps/company_modules/tests/test_services.py | Preserved
backend/apps/company_modules/urls.py | backend/apps/company_modules/urls.py | Preserved
backend/apps/company_modules/views.py | backend/apps/company_modules/controllers.py | Moved
backend/apps/invitations/__init__.py | backend/apps/invitations/__init__.py | Preserved
backend/apps/invitations/admin.py | backend/apps/invitations/admin.py | Preserved
backend/apps/invitations/apps.py | backend/apps/invitations/apps.py | Preserved
backend/apps/invitations/migrations/0001_initial.py | backend/apps/invitations/migrations/0001_initial.py | Preserved
backend/apps/invitations/migrations/0002_invitation_last_sent_at_invitation_resend_count.py | backend/apps/invitations/migrations/0002_invitation_last_sent_at_invitation_resend_count.py | Preserved
backend/apps/invitations/migrations/0003_invitationresendattempt.py | backend/apps/invitations/migrations/0003_invitationresendattempt.py | Preserved
backend/apps/invitations/migrations/0004_invitationrole.py | backend/apps/invitations/migrations/0004_invitationrole.py | Preserved
backend/apps/invitations/migrations/__init__.py | backend/apps/invitations/migrations/__init__.py | Preserved
backend/apps/invitations/models.py | backend/apps/invitations/models.py | Preserved
backend/apps/invitations/permissions.py | backend/apps/invitations/permissions.py | Preserved
backend/apps/invitations/serializers.py | backend/apps/invitations/serializers.py | Preserved
backend/apps/invitations/services.py | backend/apps/invitations/integrations.py, backend/apps/invitations/repositories.py, backend/apps/invitations/services/acceptance.py, backend/apps/invitations/services/management.py, backend/apps/invitations/services/tokens.py | Split / extracted
backend/apps/invitations/tests.py | backend/apps/invitations/tests.py | Preserved
backend/apps/invitations/urls.py | backend/apps/invitations/urls.py | Preserved
backend/apps/invitations/views.py | backend/apps/invitations/controllers/acceptance.py, backend/apps/invitations/controllers/management.py, backend/apps/invitations/repositories.py, backend/apps/invitations/services/acceptance.py, backend/apps/invitations/services/management.py | Split / extracted
backend/apps/memberships/__init__.py | backend/apps/memberships/__init__.py | Preserved
backend/apps/memberships/admin.py | backend/apps/memberships/admin.py | Preserved
backend/apps/memberships/apps.py | backend/apps/memberships/apps.py | Preserved
backend/apps/memberships/management_serializers.py | backend/apps/memberships/serializers/management.py | Moved
backend/apps/memberships/management_views.py | backend/apps/memberships/controllers/management.py, backend/apps/memberships/repositories.py, backend/apps/memberships/services/members.py | Split / extracted
backend/apps/memberships/migrations/0001_initial.py | backend/apps/memberships/migrations/0001_initial.py | Preserved
backend/apps/memberships/migrations/0002_alter_companymembership_status.py | backend/apps/memberships/migrations/0002_alter_companymembership_status.py | Preserved
backend/apps/memberships/migrations/0003_alter_companymembership_joined_at.py | backend/apps/memberships/migrations/0003_alter_companymembership_joined_at.py | Preserved
backend/apps/memberships/migrations/0004_membershiprole.py | backend/apps/memberships/migrations/0004_membershiprole.py | Preserved
backend/apps/memberships/migrations/__init__.py | backend/apps/memberships/migrations/__init__.py | Preserved
backend/apps/memberships/models.py | backend/apps/memberships/models.py | Preserved
backend/apps/memberships/permissions/__init__.py | backend/apps/memberships/permissions/__init__.py | Preserved, D4/D5 retention
backend/apps/memberships/permissions/company_access.py | backend/apps/memberships/permissions/company_access.py, backend/apps/memberships/repositories.py | Split / extracted
backend/apps/memberships/permissions/company_management.py | backend/apps/memberships/permissions/company_management.py | Preserved
backend/apps/memberships/selection_serializers.py | backend/apps/memberships/serializers/selection.py | Moved
backend/apps/memberships/selection_views.py | backend/apps/memberships/controllers/selection.py, backend/apps/memberships/repositories.py | Split / extracted
backend/apps/memberships/serializers.py | backend/apps/memberships/serializers/context.py | Moved
backend/apps/memberships/services.py | backend/apps/memberships/services/access_tokens.py | Moved
backend/apps/memberships/tests.py | backend/apps/memberships/tests.py | Preserved
backend/apps/memberships/urls.py | backend/apps/memberships/urls.py | Preserved
backend/apps/memberships/views.py | backend/apps/memberships/controllers/context.py | Moved
backend/apps/notifications/__init__.py | backend/apps/notifications/__init__.py | Preserved
backend/apps/notifications/admin.py | backend/apps/notifications/admin.py | Preserved
backend/apps/notifications/apps.py | backend/apps/notifications/apps.py | Preserved
backend/apps/notifications/consumers.py | backend/apps/notifications/consumers.py | Preserved
backend/apps/notifications/core_events.py | backend/apps/notifications/core_events.py | Preserved
backend/apps/notifications/events.py | backend/apps/notifications/events.py | Preserved
backend/apps/notifications/migrations/0001_initial.py | backend/apps/notifications/migrations/0001_initial.py | Preserved
backend/apps/notifications/migrations/__init__.py | backend/apps/notifications/migrations/__init__.py | Preserved
backend/apps/notifications/models.py | backend/apps/notifications/models.py | Preserved
backend/apps/notifications/realtime.py | backend/apps/notifications/realtime.py | Preserved
backend/apps/notifications/serializers.py | backend/apps/notifications/serializers.py | Preserved path / extracted responsibilities
backend/apps/notifications/services.py | backend/apps/notifications/services.py | Preserved path / extracted responsibilities
backend/apps/notifications/tasks.py | backend/apps/notifications/tasks.py | Preserved
backend/apps/notifications/test_core_events.py | backend/apps/notifications/tests/test_core_events.py | Moved
backend/apps/notifications/tests.py | backend/apps/notifications/tests/test_notifications.py | Moved
backend/apps/notifications/urls.py | backend/apps/notifications/urls.py | Preserved
backend/apps/notifications/views.py | backend/apps/notifications/controllers/feed.py, backend/apps/notifications/controllers/preferences.py, backend/apps/notifications/serializers.py, backend/apps/notifications/services.py | Split / extracted
backend/apps/platform_admin/__init__.py | backend/apps/platform_admin/__init__.py | Preserved
backend/apps/platform_admin/admin.py | backend/apps/platform_admin/admin.py | Preserved
backend/apps/platform_admin/apps.py | backend/apps/platform_admin/apps.py | Preserved
backend/apps/platform_admin/migrations/__init__.py | backend/apps/platform_admin/migrations/__init__.py | Preserved
backend/apps/platform_admin/models.py | backend/apps/platform_admin/models.py | Preserved
backend/apps/platform_admin/pagination.py | backend/apps/platform_admin/pagination.py | Preserved
backend/apps/platform_admin/permissions.py | backend/apps/platform_admin/permissions.py | Preserved
backend/apps/platform_admin/serializers.py | backend/apps/platform_admin/serializers.py | Preserved
backend/apps/platform_admin/services.py | backend/apps/platform_admin/repositories.py, backend/apps/platform_admin/services.py | Split / extracted
backend/apps/platform_admin/tests/__init__.py | backend/apps/platform_admin/tests/__init__.py | Preserved
backend/apps/platform_admin/tests/test_companies.py | backend/apps/platform_admin/tests/test_companies.py | Preserved
backend/apps/platform_admin/tests/test_modules.py | backend/apps/platform_admin/tests/test_modules.py | Preserved
backend/apps/platform_admin/tests/test_overview.py | backend/apps/platform_admin/tests/test_overview.py | Preserved
backend/apps/platform_admin/tests/test_permissions.py | backend/apps/platform_admin/tests/test_permissions.py | Preserved
backend/apps/platform_admin/urls.py | backend/apps/platform_admin/urls.py | Preserved
backend/apps/platform_admin/views.py | backend/apps/platform_admin/controllers/companies.py, backend/apps/platform_admin/controllers/modules.py, backend/apps/platform_admin/controllers/overview.py, backend/apps/platform_admin/repositories.py, backend/apps/platform_admin/services.py | Split / extracted
backend/apps/plugin_manager/__init__.py | backend/apps/plugin_manager/__init__.py | Preserved
backend/apps/plugin_manager/apps.py | backend/apps/plugin_manager/apps.py | Preserved
backend/apps/plugin_manager/bootstrap.py | backend/apps/plugin_manager/bootstrap.py | Preserved
backend/apps/plugin_manager/discovery.py | backend/apps/plugin_manager/discovery.py | Preserved
backend/apps/plugin_manager/exceptions.py | backend/apps/plugin_manager/exceptions.py | Preserved
backend/apps/plugin_manager/migrations/0001_initial.py | backend/apps/plugin_manager/migrations/0001_initial.py | Preserved
backend/apps/plugin_manager/migrations/0002_backfill_installed_modules.py | backend/apps/plugin_manager/migrations/0002_backfill_installed_modules.py | Preserved
backend/apps/plugin_manager/migrations/0003_modulecatalog_requires_subscription.py | backend/apps/plugin_manager/migrations/0003_modulecatalog_requires_subscription.py | Preserved
backend/apps/plugin_manager/migrations/__init__.py | backend/apps/plugin_manager/migrations/__init__.py | Preserved
backend/apps/plugin_manager/models.py | backend/apps/plugin_manager/models.py | Preserved
backend/apps/plugin_manager/registry.py | backend/apps/plugin_manager/registry.py | Preserved
backend/apps/plugin_manager/services.py | backend/apps/plugin_manager/services.py | Preserved
backend/apps/plugin_manager/tests/__init__.py | backend/apps/plugin_manager/tests/__init__.py | Preserved
backend/apps/plugin_manager/tests/test_discovery.py | backend/apps/plugin_manager/tests/test_discovery.py | Preserved
backend/apps/plugin_manager/validators.py | backend/apps/plugin_manager/validators.py | Preserved
backend/celerybeat-schedule | backend/celerybeat-schedule | Preserved, D4/D5 retention
backend/config/__init__.py | backend/config/__init__.py | Preserved
backend/config/asgi.py | backend/config/asgi.py | Preserved
backend/config/celery.py | backend/config/celery.py | Preserved
backend/config/settings.py | backend/config/settings.py | Preserved
backend/config/urls.py | backend/config/urls.py | Preserved
backend/config/wsgi.py | backend/config/wsgi.py | Preserved
backend/manage.py | backend/manage.py | Preserved
backend/requirements.txt | backend/requirements.txt | Preserved
backend/templates/emails/notification.html | backend/templates/emails/notification.html | Preserved
backend/templates/emails/notification.txt | backend/templates/emails/notification.txt | Preserved
backend/templates/emails/password_reset.html | backend/templates/emails/password_reset.html | Preserved
backend/templates/emails/verify_email.html | backend/templates/emails/verify_email.html | Preserved
frontend/.gitignore | frontend/.gitignore | Preserved
frontend/.oxlintrc.json | frontend/.oxlintrc.json | Preserved
frontend/README.md | frontend/README.md | Preserved
frontend/index.html | frontend/index.html | Preserved
frontend/package-lock.json | frontend/package-lock.json | Preserved
frontend/package.json | frontend/package.json | Preserved
frontend/public/favicon.svg | frontend/public/favicon.svg | Preserved
frontend/public/icons.svg | frontend/public/icons.svg | Preserved
frontend/src/App.css | frontend/src/app/App.css | Moved
frontend/src/App.tsx | frontend/src/app/App.tsx | Moved
frontend/src/api/auth.ts | frontend/src/features/auth/api.ts | Moved
frontend/src/api/authorization.ts | frontend/src/features/authorization/api.ts | Moved
frontend/src/api/axios.ts | frontend/src/shared/api/axios.ts | Moved
frontend/src/api/billing.ts | frontend/src/features/billing/api.ts | Moved
frontend/src/api/companies.ts | frontend/src/features/companies/api.ts | Moved
frontend/src/api/companyModules.ts | frontend/src/features/modules/api.ts | Moved
frontend/src/api/hrms.ts | frontend/src/features/hrms/api.ts | Moved
frontend/src/api/invitations.ts | frontend/src/features/members/api/invitations.ts | Moved
frontend/src/api/memberships.ts | frontend/src/features/members/api/memberships.ts | Moved
frontend/src/api/notifications.ts | frontend/src/features/notifications/api.ts | Moved
frontend/src/api/platformAdmin.ts | frontend/src/features/platform-admin/api.ts | Moved
frontend/src/assets/hero.png | frontend/src/assets/hero.png | Preserved, D4/D5 retention
frontend/src/assets/react.svg | frontend/src/assets/react.svg | Preserved, D4/D5 retention
frontend/src/assets/vite.svg | frontend/src/assets/vite.svg | Preserved, D4/D5 retention
frontend/src/components/ConfirmDialog.tsx | frontend/src/shared/components/ConfirmDialog.tsx | Moved
frontend/src/components/GoogleAuthSection.tsx | frontend/src/features/auth/components/GoogleAuthSection.tsx | Moved
frontend/src/components/PasswordInput.tsx | frontend/src/shared/components/PasswordInput.tsx | Moved
frontend/src/components/ProfileDropdown.tsx | frontend/src/features/auth/components/ProfileDropdown.tsx | Moved
frontend/src/components/authorization/PermissionGate.tsx | frontend/src/features/authorization/components/PermissionGate.tsx | Moved, D4/D5 retention
frontend/src/components/notifications/NotificationBell.tsx | frontend/src/features/notifications/components/NotificationBell.tsx | Moved
frontend/src/components/notifications/NotificationItem.tsx | frontend/src/features/notifications/components/NotificationItem.tsx | Moved
frontend/src/components/notifications/Notifications.css | frontend/src/features/notifications/components/Notifications.css | Moved
frontend/src/contexts/AuthContext.tsx | frontend/src/features/auth/AuthContext.tsx | Moved
frontend/src/contexts/NotificationContext.tsx | frontend/src/features/notifications/NotificationContext.tsx | Moved
frontend/src/contexts/PermissionContext.tsx | frontend/src/features/authorization/PermissionContext.tsx | Moved
frontend/src/index.css | frontend/src/app/styles/index.css | Moved
frontend/src/layouts/DashboardLayout.tsx | frontend/src/app/layouts/DashboardLayout.tsx | Moved
frontend/src/layouts/HrmsLayout.css | frontend/src/features/hrms/layouts/HrmsLayout.css | Moved
frontend/src/layouts/HrmsLayout.tsx | frontend/src/features/hrms/layouts/HrmsLayout.tsx | Moved
frontend/src/layouts/OnboardingLayout.css | frontend/src/features/companies/layouts/OnboardingLayout.css | Moved
frontend/src/layouts/OnboardingLayout.tsx | frontend/src/features/companies/layouts/OnboardingLayout.tsx | Moved
frontend/src/layouts/PlatformAdminLayout.css | frontend/src/app/layouts/PlatformAdminLayout.css | Moved
frontend/src/layouts/PlatformAdminLayout.tsx | frontend/src/app/layouts/PlatformAdminLayout.tsx | Moved
frontend/src/main.tsx | frontend/src/main.tsx | Preserved
frontend/src/pages/AcceptInvitationPage.tsx | frontend/src/features/members/pages/AcceptInvitationPage.tsx | Moved
frontend/src/pages/BillingPage.css | frontend/src/features/billing/pages/BillingPage.css | Moved
frontend/src/pages/BillingPage.tsx | frontend/src/features/billing/pages/BillingPage.tsx | Moved
frontend/src/pages/CompanyDetailsPage.tsx | frontend/src/features/companies/pages/CompanyDetailsPage.tsx | Moved
frontend/src/pages/CompanySelectPage.tsx | frontend/src/features/companies/pages/CompanySelectPage.tsx | Moved
frontend/src/pages/CompanySetupPage.tsx | frontend/src/features/companies/pages/CompanySetupPage.tsx | Moved
frontend/src/pages/DashboardPage.tsx | frontend/src/features/dashboard/pages/DashboardPage.tsx | Moved
frontend/src/pages/ForgotPasswordPage.tsx | frontend/src/features/auth/pages/ForgotPasswordPage.tsx | Moved
frontend/src/pages/LoginPage.tsx | frontend/src/features/auth/pages/LoginPage.tsx | Moved
frontend/src/pages/ModuleLandingPage.tsx | frontend/src/features/modules/pages/ModuleLandingPage.tsx | Moved
frontend/src/pages/ModulesPage.tsx | frontend/src/features/modules/pages/ModulesPage.tsx | Moved
frontend/src/pages/NotificationPreferencesPage.tsx | frontend/src/features/notifications/pages/NotificationPreferencesPage.tsx | Moved
frontend/src/pages/NotificationsPage.tsx | frontend/src/features/notifications/pages/NotificationsPage.tsx | Moved
frontend/src/pages/ProfilePage.tsx | frontend/src/features/auth/pages/ProfilePage.tsx | Moved
frontend/src/pages/RegisterPage.tsx | frontend/src/features/auth/pages/RegisterPage.tsx | Moved
frontend/src/pages/RegistrationSuccessPage.tsx | frontend/src/features/auth/pages/RegistrationSuccessPage.tsx | Moved
frontend/src/pages/ResetPasswordPage.tsx | frontend/src/features/auth/pages/ResetPasswordPage.tsx | Moved
frontend/src/pages/RolesPage.css | frontend/src/features/authorization/pages/RolesPage.css | Moved
frontend/src/pages/RolesPage.tsx | frontend/src/features/authorization/pages/RolesPage.tsx | Moved
frontend/src/pages/UsersPage.tsx | frontend/src/features/members/pages/UsersPage.tsx | Moved
frontend/src/pages/VerifyEmailPage.tsx | frontend/src/features/auth/pages/VerifyEmailPage.tsx | Moved
frontend/src/pages/WorkspaceSetupPage.tsx | frontend/src/features/companies/pages/WorkspaceSetupPage.tsx | Moved
frontend/src/pages/hrms/AttendancePage.tsx | frontend/src/features/hrms/pages/AttendancePage.tsx | Moved
frontend/src/pages/hrms/EmployeeForm.tsx | frontend/src/features/hrms/components/EmployeeForm.tsx | Moved
frontend/src/pages/hrms/EmployeeProfilePage.tsx | frontend/src/features/hrms/pages/EmployeeProfilePage.tsx | Moved
frontend/src/pages/hrms/EmployeesPage.css | frontend/src/features/hrms/pages/EmployeesPage.css | Moved
frontend/src/pages/hrms/EmployeesPage.tsx | frontend/src/features/hrms/pages/EmployeesPage.tsx | Moved
frontend/src/pages/hrms/HrAttendancePage.tsx | frontend/src/features/hrms/pages/HrAttendancePage.tsx | Moved
frontend/src/pages/hrms/HrLeaveApprovalsPage.tsx | frontend/src/features/hrms/pages/HrLeaveApprovalsPage.tsx | Moved
frontend/src/pages/hrms/HrLeavePage.tsx | frontend/src/features/hrms/pages/HrLeavePage.tsx | Moved
frontend/src/pages/hrms/HrmsDashboardPage.tsx | frontend/src/features/hrms/pages/HrmsDashboardPage.tsx | Moved
frontend/src/pages/hrms/LeavePage.tsx | frontend/src/features/hrms/pages/LeavePage.tsx | Moved
frontend/src/pages/platform-admin/BillingPage.css | frontend/src/features/platform-admin/pages/BillingPage.css | Moved
frontend/src/pages/platform-admin/BillingPage.tsx | frontend/src/features/platform-admin/pages/BillingPage.tsx | Moved
frontend/src/pages/platform-admin/CompaniesPage.tsx | frontend/src/features/platform-admin/pages/CompaniesPage.tsx | Moved
frontend/src/pages/platform-admin/CompanyDetailPage.tsx | frontend/src/features/platform-admin/pages/CompanyDetailPage.tsx | Moved
frontend/src/pages/platform-admin/ModulesPage.tsx | frontend/src/features/platform-admin/pages/ModulesPage.tsx | Moved
frontend/src/pages/platform-admin/OverviewPage.tsx | frontend/src/features/platform-admin/pages/OverviewPage.tsx | Moved
frontend/src/pages/platform-admin/PlatformAdminPages.css | frontend/src/features/platform-admin/pages/PlatformAdminPages.css | Moved
frontend/src/routes/GuestRoute.tsx | frontend/src/app/routes/GuestRoute.tsx | Moved
frontend/src/routes/ProtectedPermissionRoute.tsx | frontend/src/app/routes/ProtectedPermissionRoute.tsx | Moved
frontend/src/routes/ProtectedPlatformAdminRoute.tsx | frontend/src/app/routes/ProtectedPlatformAdminRoute.tsx | Moved
frontend/src/routes/ProtectedRoute.tsx | frontend/src/app/routes/ProtectedRoute.tsx | Moved
frontend/src/theme.css | frontend/src/app/styles/theme.css | Moved
frontend/src/types/auth.ts | frontend/src/features/auth/types.ts | Moved
frontend/src/types/authorization.ts | frontend/src/features/authorization/types.ts | Moved
frontend/src/types/billing.ts | frontend/src/features/billing/types.ts | Moved
frontend/src/types/company.ts | frontend/src/features/companies/types/company.ts | Moved
frontend/src/types/companyModules.ts | frontend/src/features/modules/types.ts | Moved
frontend/src/types/hrms.ts | frontend/src/features/hrms/types.ts | Moved
frontend/src/types/invitations.ts | frontend/src/features/members/types/invitations.ts | Moved
frontend/src/types/memberships.ts | frontend/src/features/members/types/memberships.ts | Moved
frontend/src/types/notifications.ts | frontend/src/features/notifications/types.ts | Moved
frontend/src/types/onboarding.ts | frontend/src/features/companies/types/onboarding.ts | Moved
frontend/src/types/platformAdmin.ts | frontend/src/features/platform-admin/types.ts | Moved
frontend/src/utils/companySession.ts | frontend/src/shared/utils/companySession.ts | Moved
frontend/src/utils/notifications.ts | frontend/src/features/notifications/utils.ts | Moved
frontend/src/utils/onboardingRoute.ts | frontend/src/features/companies/onboardingRoute.ts | Moved
frontend/src/utils/useLinkedRecord.ts | frontend/src/features/hrms/useLinkedRecord.ts | Moved
frontend/tsconfig.app.json | frontend/tsconfig.app.json | Preserved
frontend/tsconfig.json | frontend/tsconfig.json | Preserved
frontend/tsconfig.node.json | frontend/tsconfig.node.json | Preserved
frontend/vite.config.ts | frontend/vite.config.ts | Preserved
packages/pulse-plugin-sdk/pyproject.toml | packages/pulse-plugin-sdk/pyproject.toml | Preserved
packages/pulse-plugin-sdk/src/pulse_plugin_sdk.egg-info/PKG-INFO | packages/pulse-plugin-sdk/src/pulse_plugin_sdk.egg-info/PKG-INFO | Preserved, D4/D5 retention
packages/pulse-plugin-sdk/src/pulse_plugin_sdk.egg-info/SOURCES.txt | packages/pulse-plugin-sdk/src/pulse_plugin_sdk.egg-info/SOURCES.txt | Preserved, D4/D5 retention
packages/pulse-plugin-sdk/src/pulse_plugin_sdk.egg-info/dependency_links.txt | packages/pulse-plugin-sdk/src/pulse_plugin_sdk.egg-info/dependency_links.txt | Preserved, D4/D5 retention
packages/pulse-plugin-sdk/src/pulse_plugin_sdk.egg-info/top_level.txt | packages/pulse-plugin-sdk/src/pulse_plugin_sdk.egg-info/top_level.txt | Preserved, D4/D5 retention
packages/pulse-plugin-sdk/src/pulse_plugin_sdk/__init__.py | packages/pulse-plugin-sdk/src/pulse_plugin_sdk/__init__.py | Preserved
packages/pulse-plugin-sdk/src/pulse_plugin_sdk/contracts.py | packages/pulse-plugin-sdk/src/pulse_plugin_sdk/contracts.py | Preserved
plugins/hrms/pyproject.toml | plugins/hrms/pyproject.toml | Preserved
plugins/hrms/src/pulse_plugin_hrms.egg-info/PKG-INFO | plugins/hrms/src/pulse_plugin_hrms.egg-info/PKG-INFO | Preserved, D4/D5 retention
plugins/hrms/src/pulse_plugin_hrms.egg-info/SOURCES.txt | plugins/hrms/src/pulse_plugin_hrms.egg-info/SOURCES.txt | Preserved, D4/D5 retention
plugins/hrms/src/pulse_plugin_hrms.egg-info/dependency_links.txt | plugins/hrms/src/pulse_plugin_hrms.egg-info/dependency_links.txt | Preserved, D4/D5 retention
plugins/hrms/src/pulse_plugin_hrms.egg-info/entry_points.txt | plugins/hrms/src/pulse_plugin_hrms.egg-info/entry_points.txt | Preserved, D4/D5 retention
plugins/hrms/src/pulse_plugin_hrms.egg-info/requires.txt | plugins/hrms/src/pulse_plugin_hrms.egg-info/requires.txt | Preserved, D4/D5 retention
plugins/hrms/src/pulse_plugin_hrms.egg-info/top_level.txt | plugins/hrms/src/pulse_plugin_hrms.egg-info/top_level.txt | Preserved, D4/D5 retention
plugins/hrms/src/pulse_plugin_hrms/__init__.py | plugins/hrms/src/pulse_plugin_hrms/__init__.py | Preserved
plugins/hrms/src/pulse_plugin_hrms/apps.py | plugins/hrms/src/pulse_plugin_hrms/apps.py | Preserved
plugins/hrms/src/pulse_plugin_hrms/migrations/0001_initial.py | plugins/hrms/src/pulse_plugin_hrms/migrations/0001_initial.py | Preserved
plugins/hrms/src/pulse_plugin_hrms/migrations/0002_attendancerecord_attendancecorrection_and_more.py | plugins/hrms/src/pulse_plugin_hrms/migrations/0002_attendancerecord_attendancecorrection_and_more.py | Preserved
plugins/hrms/src/pulse_plugin_hrms/migrations/0003_leaverequest_leaverequesthistory_leavetype_and_more.py | plugins/hrms/src/pulse_plugin_hrms/migrations/0003_leaverequest_leaverequesthistory_leavetype_and_more.py | Preserved
plugins/hrms/src/pulse_plugin_hrms/migrations/0004_leaverequest_reporting_manager.py | plugins/hrms/src/pulse_plugin_hrms/migrations/0004_leaverequest_reporting_manager.py | Preserved
plugins/hrms/src/pulse_plugin_hrms/migrations/__init__.py | plugins/hrms/src/pulse_plugin_hrms/migrations/__init__.py | Preserved
plugins/hrms/src/pulse_plugin_hrms/models.py | plugins/hrms/src/pulse_plugin_hrms/models.py | Preserved
plugins/hrms/src/pulse_plugin_hrms/notifications.py | plugins/hrms/src/pulse_plugin_hrms/notifications.py, plugins/hrms/src/pulse_plugin_hrms/repositories.py | Split / extracted
plugins/hrms/src/pulse_plugin_hrms/permissions.py | plugins/hrms/src/pulse_plugin_hrms/permissions.py | Preserved
plugins/hrms/src/pulse_plugin_hrms/plugin.py | plugins/hrms/src/pulse_plugin_hrms/plugin.py | Preserved
plugins/hrms/src/pulse_plugin_hrms/serializers.py | plugins/hrms/src/pulse_plugin_hrms/serializers/attendance.py, plugins/hrms/src/pulse_plugin_hrms/serializers/employees.py, plugins/hrms/src/pulse_plugin_hrms/serializers/leave.py, plugins/hrms/src/pulse_plugin_hrms/serializers/organization.py | Split / extracted
plugins/hrms/src/pulse_plugin_hrms/services.py | plugins/hrms/src/pulse_plugin_hrms/services/attendance.py, plugins/hrms/src/pulse_plugin_hrms/services/dashboard.py, plugins/hrms/src/pulse_plugin_hrms/services/employees.py, plugins/hrms/src/pulse_plugin_hrms/services/leave.py, plugins/hrms/src/pulse_plugin_hrms/services/scope.py | Split / extracted
plugins/hrms/src/pulse_plugin_hrms/tasks.py | plugins/hrms/src/pulse_plugin_hrms/tasks.py | Preserved
plugins/hrms/src/pulse_plugin_hrms/templates/pulse_plugin_hrms/emails/leave_decided.html | plugins/hrms/src/pulse_plugin_hrms/templates/pulse_plugin_hrms/emails/leave_decided.html | Preserved
plugins/hrms/src/pulse_plugin_hrms/templates/pulse_plugin_hrms/emails/leave_decided.txt | plugins/hrms/src/pulse_plugin_hrms/templates/pulse_plugin_hrms/emails/leave_decided.txt | Preserved
plugins/hrms/src/pulse_plugin_hrms/templates/pulse_plugin_hrms/emails/leave_submitted.html | plugins/hrms/src/pulse_plugin_hrms/templates/pulse_plugin_hrms/emails/leave_submitted.html | Preserved
plugins/hrms/src/pulse_plugin_hrms/templates/pulse_plugin_hrms/emails/leave_submitted.txt | plugins/hrms/src/pulse_plugin_hrms/templates/pulse_plugin_hrms/emails/leave_submitted.txt | Preserved
plugins/hrms/src/pulse_plugin_hrms/urls.py | plugins/hrms/src/pulse_plugin_hrms/controllers/dashboard.py, plugins/hrms/src/pulse_plugin_hrms/urls.py | Split / extracted
plugins/hrms/src/pulse_plugin_hrms/views.py | plugins/hrms/src/pulse_plugin_hrms/controllers/attendance.py, plugins/hrms/src/pulse_plugin_hrms/controllers/base.py, plugins/hrms/src/pulse_plugin_hrms/controllers/dashboard.py, plugins/hrms/src/pulse_plugin_hrms/controllers/employees.py, plugins/hrms/src/pulse_plugin_hrms/controllers/leave.py, plugins/hrms/src/pulse_plugin_hrms/controllers/organization.py, plugins/hrms/src/pulse_plugin_hrms/repositories.py, plugins/hrms/src/pulse_plugin_hrms/services/dashboard.py, plugins/hrms/src/pulse_plugin_hrms/services/leave.py | Split / extracted
plugins/project-management/pyproject.toml | plugins/project-management/pyproject.toml | Preserved
plugins/project-management/src/pulse_plugin_project_management.egg-info/PKG-INFO | plugins/project-management/src/pulse_plugin_project_management.egg-info/PKG-INFO | Preserved, D4/D5 retention
plugins/project-management/src/pulse_plugin_project_management.egg-info/SOURCES.txt | plugins/project-management/src/pulse_plugin_project_management.egg-info/SOURCES.txt | Preserved, D4/D5 retention
plugins/project-management/src/pulse_plugin_project_management.egg-info/dependency_links.txt | plugins/project-management/src/pulse_plugin_project_management.egg-info/dependency_links.txt | Preserved, D4/D5 retention
plugins/project-management/src/pulse_plugin_project_management.egg-info/entry_points.txt | plugins/project-management/src/pulse_plugin_project_management.egg-info/entry_points.txt | Preserved, D4/D5 retention
plugins/project-management/src/pulse_plugin_project_management.egg-info/requires.txt | plugins/project-management/src/pulse_plugin_project_management.egg-info/requires.txt | Preserved, D4/D5 retention
plugins/project-management/src/pulse_plugin_project_management.egg-info/top_level.txt | plugins/project-management/src/pulse_plugin_project_management.egg-info/top_level.txt | Preserved, D4/D5 retention
plugins/project-management/src/pulse_plugin_project_management/__init__.py | plugins/project-management/src/pulse_plugin_project_management/__init__.py | Preserved
plugins/project-management/src/pulse_plugin_project_management/apps.py | plugins/project-management/src/pulse_plugin_project_management/apps.py | Preserved
plugins/project-management/src/pulse_plugin_project_management/plugin.py | plugins/project-management/src/pulse_plugin_project_management/plugin.py | Preserved
plugins/project-management/src/pulse_plugin_project_management/urls.py | plugins/project-management/src/pulse_plugin_project_management/urls.py | Preserved
~~~

</details>

<details>
<summary>Added backend and plugin destinations, including layer markers</summary>

~~~text
backend/apps/accounts/controllers/__init__.py
backend/apps/accounts/controllers/csrf.py
backend/apps/accounts/controllers/email_verification.py
backend/apps/accounts/controllers/google_login.py
backend/apps/accounts/controllers/login.py
backend/apps/accounts/controllers/logout.py
backend/apps/accounts/controllers/password_reset.py
backend/apps/accounts/controllers/profile.py
backend/apps/accounts/controllers/registration.py
backend/apps/accounts/controllers/token_refresh.py
backend/apps/accounts/integrations/__init__.py
backend/apps/accounts/integrations/email_sender.py
backend/apps/accounts/integrations/google_auth.py
backend/apps/accounts/integrations/password_reset_email.py
backend/apps/accounts/serializers/password_reset.py
backend/apps/accounts/tests/__init__.py
backend/apps/accounts/tests/test_google_account.py
backend/apps/accounts/tests/test_google_login_api.py
backend/apps/authorization/controllers/__init__.py
backend/apps/authorization/controllers/permissions.py
backend/apps/authorization/controllers/roles.py
backend/apps/authorization/repositories.py
backend/apps/authorization/services/__init__.py
backend/apps/authorization/services/membership_roles.py
backend/apps/authorization/services/permission_registration.py
backend/apps/authorization/services/provisioning.py
backend/apps/authorization/services/roles.py
backend/apps/authorization/tests/__init__.py
backend/apps/billing/controllers/__init__.py
backend/apps/billing/controllers/payments.py
backend/apps/billing/controllers/pricing.py
backend/apps/billing/controllers/subscriptions.py
backend/apps/billing/controllers/webhooks.py
backend/apps/billing/integrations/__init__.py
backend/apps/billing/integrations/razorpay.py
backend/apps/billing/permissions.py
backend/apps/companies/controllers/__init__.py
backend/apps/companies/controllers/onboarding.py
backend/apps/companies/controllers/profile.py
backend/apps/company_modules/controllers.py
backend/apps/company_modules/repositories.py
backend/apps/company_modules/services/__init__.py
backend/apps/company_modules/services/catalog.py
backend/apps/company_modules/services/lifecycle.py
backend/apps/invitations/controllers/__init__.py
backend/apps/invitations/controllers/acceptance.py
backend/apps/invitations/controllers/management.py
backend/apps/invitations/integrations.py
backend/apps/invitations/repositories.py
backend/apps/invitations/services/__init__.py
backend/apps/invitations/services/acceptance.py
backend/apps/invitations/services/management.py
backend/apps/invitations/services/tokens.py
backend/apps/memberships/controllers/__init__.py
backend/apps/memberships/controllers/context.py
backend/apps/memberships/controllers/management.py
backend/apps/memberships/controllers/selection.py
backend/apps/memberships/repositories.py
backend/apps/memberships/serializers/__init__.py
backend/apps/memberships/serializers/context.py
backend/apps/memberships/serializers/management.py
backend/apps/memberships/serializers/selection.py
backend/apps/memberships/services/__init__.py
backend/apps/memberships/services/access_tokens.py
backend/apps/memberships/services/members.py
backend/apps/notifications/controllers/__init__.py
backend/apps/notifications/controllers/feed.py
backend/apps/notifications/controllers/preferences.py
backend/apps/notifications/tests/__init__.py
backend/apps/notifications/tests/test_core_events.py
backend/apps/notifications/tests/test_notifications.py
backend/apps/platform_admin/controllers/__init__.py
backend/apps/platform_admin/controllers/companies.py
backend/apps/platform_admin/controllers/modules.py
backend/apps/platform_admin/controllers/overview.py
backend/apps/platform_admin/repositories.py
plugins/hrms/src/pulse_plugin_hrms/controllers/__init__.py
plugins/hrms/src/pulse_plugin_hrms/controllers/attendance.py
plugins/hrms/src/pulse_plugin_hrms/controllers/base.py
plugins/hrms/src/pulse_plugin_hrms/controllers/dashboard.py
plugins/hrms/src/pulse_plugin_hrms/controllers/employees.py
plugins/hrms/src/pulse_plugin_hrms/controllers/leave.py
plugins/hrms/src/pulse_plugin_hrms/controllers/organization.py
plugins/hrms/src/pulse_plugin_hrms/repositories.py
plugins/hrms/src/pulse_plugin_hrms/serializers/__init__.py
plugins/hrms/src/pulse_plugin_hrms/serializers/attendance.py
plugins/hrms/src/pulse_plugin_hrms/serializers/employees.py
plugins/hrms/src/pulse_plugin_hrms/serializers/leave.py
plugins/hrms/src/pulse_plugin_hrms/serializers/organization.py
plugins/hrms/src/pulse_plugin_hrms/services/__init__.py
plugins/hrms/src/pulse_plugin_hrms/services/attendance.py
plugins/hrms/src/pulse_plugin_hrms/services/dashboard.py
plugins/hrms/src/pulse_plugin_hrms/services/employees.py
plugins/hrms/src/pulse_plugin_hrms/services/leave.py
plugins/hrms/src/pulse_plugin_hrms/services/scope.py
~~~

</details>

## Appendix C — Test identity changes and approved additions

<details>
<summary>Original IDs whose module moved</summary>

~~~text
apps.accounts.test_google_login_api.GoogleLoginAPITests.test_existing_linked_google_account_can_login -> apps.accounts.tests.test_google_login_api.GoogleLoginAPITests.test_existing_linked_google_account_can_login
apps.accounts.test_google_login_api.GoogleLoginAPITests.test_existing_unlinked_email_returns_409 -> apps.accounts.tests.test_google_login_api.GoogleLoginAPITests.test_existing_unlinked_email_returns_409
apps.accounts.test_google_login_api.GoogleLoginAPITests.test_inactive_linked_account_returns_401 -> apps.accounts.tests.test_google_login_api.GoogleLoginAPITests.test_inactive_linked_account_returns_401
apps.accounts.test_google_login_api.GoogleLoginAPITests.test_invalid_google_credential_returns_401 -> apps.accounts.tests.test_google_login_api.GoogleLoginAPITests.test_invalid_google_credential_returns_401
apps.accounts.test_google_login_api.GoogleLoginAPITests.test_missing_credential_returns_400 -> apps.accounts.tests.test_google_login_api.GoogleLoginAPITests.test_missing_credential_returns_400
apps.accounts.test_google_login_api.GoogleLoginAPITests.test_successful_login_creates_user_and_returns_tokens -> apps.accounts.tests.test_google_login_api.GoogleLoginAPITests.test_successful_login_creates_user_and_returns_tokens
apps.accounts.test_google_login_api.GoogleSharedFlowTests.test_account_linked_to_other_google_identity_is_conflict -> apps.accounts.tests.test_google_login_api.GoogleSharedFlowTests.test_account_linked_to_other_google_identity_is_conflict
apps.accounts.test_google_login_api.GoogleSharedFlowTests.test_google_identity_linked_to_other_user_is_not_reassigned -> apps.accounts.tests.test_google_login_api.GoogleSharedFlowTests.test_google_identity_linked_to_other_user_is_not_reassigned
apps.accounts.test_google_login_api.GoogleSharedFlowTests.test_inactive_linked_account_cannot_sign_in -> apps.accounts.tests.test_google_login_api.GoogleSharedFlowTests.test_inactive_linked_account_cannot_sign_in
apps.accounts.test_google_login_api.GoogleSharedFlowTests.test_inactive_manual_account_cannot_link -> apps.accounts.tests.test_google_login_api.GoogleSharedFlowTests.test_inactive_manual_account_cannot_link
apps.accounts.test_google_login_api.GoogleSharedFlowTests.test_linked_account_ignores_supplied_password -> apps.accounts.tests.test_google_login_api.GoogleSharedFlowTests.test_linked_account_ignores_supplied_password
apps.accounts.test_google_login_api.GoogleSharedFlowTests.test_linked_account_signs_in_without_password -> apps.accounts.tests.test_google_login_api.GoogleSharedFlowTests.test_linked_account_signs_in_without_password
apps.accounts.test_google_login_api.GoogleSharedFlowTests.test_manual_account_links_with_correct_password -> apps.accounts.tests.test_google_login_api.GoogleSharedFlowTests.test_manual_account_links_with_correct_password
apps.accounts.test_google_login_api.GoogleSharedFlowTests.test_manual_account_requires_password_to_link -> apps.accounts.tests.test_google_login_api.GoogleSharedFlowTests.test_manual_account_requires_password_to_link
apps.accounts.test_google_login_api.GoogleSharedFlowTests.test_manual_account_wrong_password_is_rejected -> apps.accounts.tests.test_google_login_api.GoogleSharedFlowTests.test_manual_account_wrong_password_is_rejected
apps.accounts.test_google_login_api.GoogleSharedFlowTests.test_new_google_account_is_created_verified -> apps.accounts.tests.test_google_login_api.GoogleSharedFlowTests.test_new_google_account_is_created_verified
apps.accounts.test_google_login_api.GoogleSharedFlowTests.test_unverified_manual_account_becomes_verified_on_link -> apps.accounts.tests.test_google_login_api.GoogleSharedFlowTests.test_unverified_manual_account_becomes_verified_on_link
apps.accounts.test_google_login_api.GoogleTokenVerificationTests.test_unverified_google_email_is_rejected -> apps.accounts.tests.test_google_login_api.GoogleTokenVerificationTests.test_unverified_google_email_is_rejected
apps.accounts.tests.GoogleAccountServiceTests.test_creates_new_google_user -> apps.accounts.tests.test_google_account.GoogleAccountServiceTests.test_creates_new_google_user
apps.accounts.tests.GoogleAccountServiceTests.test_creates_verified_email_timestamp -> apps.accounts.tests.test_google_account.GoogleAccountServiceTests.test_creates_verified_email_timestamp
apps.accounts.tests.GoogleAccountServiceTests.test_does_not_automatically_link_existing_email -> apps.accounts.tests.test_google_account.GoogleAccountServiceTests.test_does_not_automatically_link_existing_email
apps.accounts.tests.GoogleAccountServiceTests.test_normalizes_email -> apps.accounts.tests.test_google_account.GoogleAccountServiceTests.test_normalizes_email
apps.accounts.tests.GoogleAccountServiceTests.test_rejects_inactive_linked_user -> apps.accounts.tests.test_google_account.GoogleAccountServiceTests.test_rejects_inactive_linked_user
apps.accounts.tests.GoogleAccountServiceTests.test_returns_existing_linked_user -> apps.accounts.tests.test_google_account.GoogleAccountServiceTests.test_returns_existing_linked_user
apps.accounts.tests.GoogleCredentialVerificationTests.test_accepts_valid_google_credential -> apps.accounts.tests.test_google_account.GoogleCredentialVerificationTests.test_accepts_valid_google_credential
apps.accounts.tests.GoogleCredentialVerificationTests.test_rejects_empty_credential -> apps.accounts.tests.test_google_account.GoogleCredentialVerificationTests.test_rejects_empty_credential
apps.accounts.tests.GoogleCredentialVerificationTests.test_rejects_invalid_issuer -> apps.accounts.tests.test_google_account.GoogleCredentialVerificationTests.test_rejects_invalid_issuer
apps.accounts.tests.GoogleCredentialVerificationTests.test_rejects_invalid_token -> apps.accounts.tests.test_google_account.GoogleCredentialVerificationTests.test_rejects_invalid_token
apps.accounts.tests.GoogleCredentialVerificationTests.test_rejects_missing_google_client_id -> apps.accounts.tests.test_google_account.GoogleCredentialVerificationTests.test_rejects_missing_google_client_id
apps.accounts.tests.GoogleCredentialVerificationTests.test_rejects_missing_subject -> apps.accounts.tests.test_google_account.GoogleCredentialVerificationTests.test_rejects_missing_subject
apps.accounts.tests.GoogleCredentialVerificationTests.test_rejects_unverified_email -> apps.accounts.tests.test_google_account.GoogleCredentialVerificationTests.test_rejects_unverified_email
apps.notifications.test_core_events.CompanyEventTests.test_onboarding_notifies_platform_admins_only -> apps.notifications.tests.test_core_events.CompanyEventTests.test_onboarding_notifies_platform_admins_only
apps.notifications.test_core_events.CompanyEventTests.test_platform_suspension_notifies_company_managers_by_email -> apps.notifications.tests.test_core_events.CompanyEventTests.test_platform_suspension_notifies_company_managers_by_email
apps.notifications.test_core_events.ModuleAndBillingEventTests.test_module_change_notifies_configurers_except_actor -> apps.notifications.tests.test_core_events.ModuleAndBillingEventTests.test_module_change_notifies_configurers_except_actor
apps.notifications.test_core_events.ModuleAndBillingEventTests.test_subscription_events_reach_billing_managers_once -> apps.notifications.tests.test_core_events.ModuleAndBillingEventTests.test_subscription_events_reach_billing_managers_once
apps.notifications.test_core_events.UserEventTests.test_invitation_accepted_notifies_inviter -> apps.notifications.tests.test_core_events.UserEventTests.test_invitation_accepted_notifies_inviter
apps.notifications.test_core_events.UserEventTests.test_role_change_notifies_the_member -> apps.notifications.tests.test_core_events.UserEventTests.test_role_change_notifies_the_member
apps.notifications.test_core_events.UserEventTests.test_suspension_is_emailed_and_reactivation_is_in_app -> apps.notifications.tests.test_core_events.UserEventTests.test_suspension_is_emailed_and_reactivation_is_in_app
apps.notifications.tests.FeedScopeTests.test_cannot_read_or_mark_other_company_notification -> apps.notifications.tests.test_notifications.FeedScopeTests.test_cannot_read_or_mark_other_company_notification
apps.notifications.tests.FeedScopeTests.test_cannot_touch_another_users_notification -> apps.notifications.tests.test_notifications.FeedScopeTests.test_cannot_touch_another_users_notification
apps.notifications.tests.FeedScopeTests.test_feed_only_shows_active_company -> apps.notifications.tests.test_notifications.FeedScopeTests.test_feed_only_shows_active_company
apps.notifications.tests.FeedScopeTests.test_platform_events_never_carry_a_company -> apps.notifications.tests.test_notifications.FeedScopeTests.test_platform_events_never_carry_a_company
apps.notifications.tests.FeedScopeTests.test_platform_feed_requires_platform_admin -> apps.notifications.tests.test_notifications.FeedScopeTests.test_platform_feed_requires_platform_admin
apps.notifications.tests.FeedScopeTests.test_suspended_membership_has_no_feed -> apps.notifications.tests.test_notifications.FeedScopeTests.test_suspended_membership_has_no_feed
apps.notifications.tests.MembershipFilterTests.test_no_in_app_row_for_non_members_or_suspended_members -> apps.notifications.tests.test_notifications.MembershipFilterTests.test_no_in_app_row_for_non_members_or_suspended_members
apps.notifications.tests.MembershipFilterTests.test_suspended_member_still_gets_mandatory_email -> apps.notifications.tests.test_notifications.MembershipFilterTests.test_suspended_member_still_gets_mandatory_email
apps.notifications.tests.NotifyTests.test_actor_is_not_notified -> apps.notifications.tests.test_notifications.NotifyTests.test_actor_is_not_notified
apps.notifications.tests.NotifyTests.test_dedupe_key_sends_once -> apps.notifications.tests.test_notifications.NotifyTests.test_dedupe_key_sends_once
apps.notifications.tests.NotifyTests.test_email_follows_defaults_and_preferences -> apps.notifications.tests.test_notifications.NotifyTests.test_email_follows_defaults_and_preferences
apps.notifications.tests.NotifyTests.test_in_app_opt_out_is_respected -> apps.notifications.tests.test_notifications.NotifyTests.test_in_app_opt_out_is_respected
apps.notifications.tests.NotifyTests.test_mandatory_event_ignores_in_app_opt_out -> apps.notifications.tests.test_notifications.NotifyTests.test_mandatory_event_ignores_in_app_opt_out
apps.notifications.tests.NotifyTests.test_rollback_creates_nothing -> apps.notifications.tests.test_notifications.NotifyTests.test_rollback_creates_nothing
apps.notifications.tests.PreferenceApiTests.test_lists_only_relevant_events_and_saves_globally -> apps.notifications.tests.test_notifications.PreferenceApiTests.test_lists_only_relevant_events_and_saves_globally
apps.notifications.tests.PreferenceApiTests.test_members_without_preference_permission_are_refused -> apps.notifications.tests.test_notifications.PreferenceApiTests.test_members_without_preference_permission_are_refused
apps.notifications.tests.ReadStateTests.test_mark_all_read_leaves_newer_items -> apps.notifications.tests.test_notifications.ReadStateTests.test_mark_all_read_leaves_newer_items
apps.notifications.tests.ReadStateTests.test_mark_read_and_unread -> apps.notifications.tests.test_notifications.ReadStateTests.test_mark_read_and_unread
apps.notifications.tests.ReadStateTests.test_unread_filter -> apps.notifications.tests.test_notifications.ReadStateTests.test_unread_filter
apps.notifications.tests.RecipientTests.test_users_with_permission -> apps.notifications.tests.test_notifications.RecipientTests.test_users_with_permission
apps.notifications.tests.WebSocketTests.test_bad_ticket_is_rejected -> apps.notifications.tests.test_notifications.WebSocketTests.test_bad_ticket_is_rejected
apps.notifications.tests.WebSocketTests.test_receives_only_active_company_pushes -> apps.notifications.tests.test_notifications.WebSocketTests.test_receives_only_active_company_pushes
apps.notifications.tests.WebSocketTests.test_suspended_member_is_rejected -> apps.notifications.tests.test_notifications.WebSocketTests.test_suspended_member_is_rejected
~~~

</details>

<details>
<summary>24 characterization additions</summary>

~~~text
apps.billing.tests.test_pricing.CheckoutValidationTests.test_member_is_denied_before_checkout_validation
apps.billing.tests.test_pricing.CheckoutValidationTests.test_rejects_free_module
apps.billing.tests.test_pricing.CheckoutValidationTests.test_rejects_missing_price
apps.billing.tests.test_pricing.CheckoutValidationTests.test_rejects_unavailable_module
apps.billing.tests.test_pricing.CheckoutValidationTests.test_rejects_zero_price_for_selected_cycle
apps.companies.tests.CompanyOnboardingSetupTests.test_invalid_phone_is_rejected_and_nothing_is_created
apps.companies.tests.CompanyOnboardingSetupTests.test_second_setup_for_same_user_returns_conflict_and_creates_nothing
apps.companies.tests.CompanyOnboardingSetupTests.test_setup_provisions_protected_company_admin_role_for_owner
apps.companies.tests.CompanyOnboardingSetupTests.test_setup_rolls_back_when_role_provisioning_fails
apps.companies.tests.CompanyOnboardingSetupTests.test_unauthenticated_request_is_rejected
apps.companies.tests.CompanyOnboardingSetupTests.test_unknown_company_size_is_rejected
apps.companies.tests.CompanyOnboardingSetupTests.test_unverified_user_is_rejected_and_nothing_is_created
apps.companies.tests.CompanyOnboardingSetupTests.test_verified_user_creates_company_with_owner_membership
apps.company_modules.tests.test_hrms_dashboard_integration.HRMSDashboardIntegrationTests.test_dashboard_combines_company_attendance_and_team_employee_and_leave_totals
apps.company_modules.tests.test_hrms_leave_management.HRMSLeaveManagementTests.test_balance_list_creates_only_scoped_active_balances_for_company_local_year
apps.invitations.tests.InvitationAPITests.test_revoke_persists_expired_status_before_returning_error
apps.invitations.tests.InvitationAPITests.test_validate_persists_expired_status_before_returning_error
apps.notifications.tests.test_notifications.NotifyTests.test_dispatch_waits_for_commit_and_pushes_before_email
apps.notifications.tests.test_notifications.NotifyTests.test_rollback_discards_dispatch_callback
apps.platform_admin.tests.test_companies.PlatformAdminCompanyTests.test_already_active_company_cannot_be_activated_again
apps.platform_admin.tests.test_companies.PlatformAdminCompanyTests.test_status_change_rolls_back_with_its_notification
apps.platform_admin.tests.test_modules.PlatformAdminModuleTests.test_module_availability_requires_registered_plugin_code
apps.platform_admin.tests.test_permissions.PlatformAdminPermissionTests.test_company_roles_cannot_use_platform_lifecycle_actions
apps.platform_admin.tests.test_permissions.PlatformAdminPermissionTests.test_platform_overview_requires_superuser_to_be_active
~~~

</details>

## Planning references

- [Original audit and defects](01-current-architecture-audit.md)
- [Target layers and decisions](02-target-architecture.md)
- [Approved path mapping](03-file-migration-mapping.md)
- [Dependency and risk analysis](04-dependency-and-risk-analysis.md)
- [Implementation roadmap](05-implementation-roadmap.md)
- [Validation and acceptance plan](06-validation-and-acceptance-plan.md)
- [Phase 10 frontend evidence](07-phase-10-frontend-completion.md)
