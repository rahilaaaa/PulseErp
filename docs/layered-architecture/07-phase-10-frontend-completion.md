# Phase 10 — Frontend Architecture

Phase 10 is complete and approved. The frontend has 95 source files. 91 moved to their approved destinations. The full backend suite passed all 395 tests with zero skips. See [Phase 11 final verification](08-final-architecture-verification.md) for the subsequent regression and architecture audit.

## Source layout

The inventories cover the frontend source tree, public assets and top-level project files. The local environment file is listed by name only. Installed dependencies and generated output are covered by the configuration and build checks below.

<details>
<summary>Complete before and after trees</summary>

Before

~~~text
frontend/
  public/
    favicon.svg
    icons.svg
  src/
    api/
      auth.ts
      authorization.ts
      axios.ts
      billing.ts
      companies.ts
      companyModules.ts
      hrms.ts
      invitations.ts
      memberships.ts
      notifications.ts
      platformAdmin.ts
    assets/
      hero.png
      react.svg
      vite.svg
    components/
      authorization/
        PermissionGate.tsx
      notifications/
        NotificationBell.tsx
        NotificationItem.tsx
        Notifications.css
      ConfirmDialog.tsx
      GoogleAuthSection.tsx
      PasswordInput.tsx
      ProfileDropdown.tsx
    contexts/
      AuthContext.tsx
      NotificationContext.tsx
      PermissionContext.tsx
    layouts/
      DashboardLayout.tsx
      HrmsLayout.css
      HrmsLayout.tsx
      OnboardingLayout.css
      OnboardingLayout.tsx
      PlatformAdminLayout.css
      PlatformAdminLayout.tsx
    pages/
      hrms/
        AttendancePage.tsx
        EmployeeForm.tsx
        EmployeeProfilePage.tsx
        EmployeesPage.css
        EmployeesPage.tsx
        HrAttendancePage.tsx
        HrLeaveApprovalsPage.tsx
        HrLeavePage.tsx
        HrmsDashboardPage.tsx
        LeavePage.tsx
      platform-admin/
        BillingPage.css
        BillingPage.tsx
        CompaniesPage.tsx
        CompanyDetailPage.tsx
        ModulesPage.tsx
        OverviewPage.tsx
        PlatformAdminPages.css
      AcceptInvitationPage.tsx
      BillingPage.css
      BillingPage.tsx
      CompanyDetailsPage.tsx
      CompanySelectPage.tsx
      CompanySetupPage.tsx
      DashboardPage.tsx
      ForgotPasswordPage.tsx
      LoginPage.tsx
      ModuleLandingPage.tsx
      ModulesPage.tsx
      NotificationPreferencesPage.tsx
      NotificationsPage.tsx
      ProfilePage.tsx
      RegisterPage.tsx
      RegistrationSuccessPage.tsx
      ResetPasswordPage.tsx
      RolesPage.css
      RolesPage.tsx
      UsersPage.tsx
      VerifyEmailPage.tsx
      WorkspaceSetupPage.tsx
    routes/
      GuestRoute.tsx
      ProtectedPermissionRoute.tsx
      ProtectedPlatformAdminRoute.tsx
      ProtectedRoute.tsx
    types/
      auth.ts
      authorization.ts
      billing.ts
      company.ts
      companyModules.ts
      hrms.ts
      invitations.ts
      memberships.ts
      notifications.ts
      onboarding.ts
      platformAdmin.ts
    utils/
      companySession.ts
      notifications.ts
      onboardingRoute.ts
      useLinkedRecord.ts
    App.css
    App.tsx
    index.css
    main.tsx
    theme.css
  .env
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
~~~

After

~~~text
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
  .env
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
~~~

</details>

<details>
<summary>All 91 file moves and renames</summary>

Paths are relative to frontend/.

~~~text
src/App.css -> src/app/App.css
src/App.tsx -> src/app/App.tsx
src/api/auth.ts -> src/features/auth/api.ts
src/api/authorization.ts -> src/features/authorization/api.ts
src/api/axios.ts -> src/shared/api/axios.ts
src/api/billing.ts -> src/features/billing/api.ts
src/api/companies.ts -> src/features/companies/api.ts
src/api/companyModules.ts -> src/features/modules/api.ts
src/api/hrms.ts -> src/features/hrms/api.ts
src/api/invitations.ts -> src/features/members/api/invitations.ts
src/api/memberships.ts -> src/features/members/api/memberships.ts
src/api/notifications.ts -> src/features/notifications/api.ts
src/api/platformAdmin.ts -> src/features/platform-admin/api.ts
src/components/ConfirmDialog.tsx -> src/shared/components/ConfirmDialog.tsx
src/components/GoogleAuthSection.tsx -> src/features/auth/components/GoogleAuthSection.tsx
src/components/PasswordInput.tsx -> src/shared/components/PasswordInput.tsx
src/components/ProfileDropdown.tsx -> src/features/auth/components/ProfileDropdown.tsx
src/components/authorization/PermissionGate.tsx -> src/features/authorization/components/PermissionGate.tsx
src/components/notifications/NotificationBell.tsx -> src/features/notifications/components/NotificationBell.tsx
src/components/notifications/NotificationItem.tsx -> src/features/notifications/components/NotificationItem.tsx
src/components/notifications/Notifications.css -> src/features/notifications/components/Notifications.css
src/contexts/AuthContext.tsx -> src/features/auth/AuthContext.tsx
src/contexts/NotificationContext.tsx -> src/features/notifications/NotificationContext.tsx
src/contexts/PermissionContext.tsx -> src/features/authorization/PermissionContext.tsx
src/index.css -> src/app/styles/index.css
src/layouts/DashboardLayout.tsx -> src/app/layouts/DashboardLayout.tsx
src/layouts/HrmsLayout.css -> src/features/hrms/layouts/HrmsLayout.css
src/layouts/HrmsLayout.tsx -> src/features/hrms/layouts/HrmsLayout.tsx
src/layouts/OnboardingLayout.css -> src/features/companies/layouts/OnboardingLayout.css
src/layouts/OnboardingLayout.tsx -> src/features/companies/layouts/OnboardingLayout.tsx
src/layouts/PlatformAdminLayout.css -> src/app/layouts/PlatformAdminLayout.css
src/layouts/PlatformAdminLayout.tsx -> src/app/layouts/PlatformAdminLayout.tsx
src/pages/AcceptInvitationPage.tsx -> src/features/members/pages/AcceptInvitationPage.tsx
src/pages/BillingPage.css -> src/features/billing/pages/BillingPage.css
src/pages/BillingPage.tsx -> src/features/billing/pages/BillingPage.tsx
src/pages/CompanyDetailsPage.tsx -> src/features/companies/pages/CompanyDetailsPage.tsx
src/pages/CompanySelectPage.tsx -> src/features/companies/pages/CompanySelectPage.tsx
src/pages/CompanySetupPage.tsx -> src/features/companies/pages/CompanySetupPage.tsx
src/pages/DashboardPage.tsx -> src/features/dashboard/pages/DashboardPage.tsx
src/pages/ForgotPasswordPage.tsx -> src/features/auth/pages/ForgotPasswordPage.tsx
src/pages/LoginPage.tsx -> src/features/auth/pages/LoginPage.tsx
src/pages/ModuleLandingPage.tsx -> src/features/modules/pages/ModuleLandingPage.tsx
src/pages/ModulesPage.tsx -> src/features/modules/pages/ModulesPage.tsx
src/pages/NotificationPreferencesPage.tsx -> src/features/notifications/pages/NotificationPreferencesPage.tsx
src/pages/NotificationsPage.tsx -> src/features/notifications/pages/NotificationsPage.tsx
src/pages/ProfilePage.tsx -> src/features/auth/pages/ProfilePage.tsx
src/pages/RegisterPage.tsx -> src/features/auth/pages/RegisterPage.tsx
src/pages/RegistrationSuccessPage.tsx -> src/features/auth/pages/RegistrationSuccessPage.tsx
src/pages/ResetPasswordPage.tsx -> src/features/auth/pages/ResetPasswordPage.tsx
src/pages/RolesPage.css -> src/features/authorization/pages/RolesPage.css
src/pages/RolesPage.tsx -> src/features/authorization/pages/RolesPage.tsx
src/pages/UsersPage.tsx -> src/features/members/pages/UsersPage.tsx
src/pages/VerifyEmailPage.tsx -> src/features/auth/pages/VerifyEmailPage.tsx
src/pages/WorkspaceSetupPage.tsx -> src/features/companies/pages/WorkspaceSetupPage.tsx
src/pages/hrms/AttendancePage.tsx -> src/features/hrms/pages/AttendancePage.tsx
src/pages/hrms/EmployeeForm.tsx -> src/features/hrms/components/EmployeeForm.tsx
src/pages/hrms/EmployeeProfilePage.tsx -> src/features/hrms/pages/EmployeeProfilePage.tsx
src/pages/hrms/EmployeesPage.css -> src/features/hrms/pages/EmployeesPage.css
src/pages/hrms/EmployeesPage.tsx -> src/features/hrms/pages/EmployeesPage.tsx
src/pages/hrms/HrAttendancePage.tsx -> src/features/hrms/pages/HrAttendancePage.tsx
src/pages/hrms/HrLeaveApprovalsPage.tsx -> src/features/hrms/pages/HrLeaveApprovalsPage.tsx
src/pages/hrms/HrLeavePage.tsx -> src/features/hrms/pages/HrLeavePage.tsx
src/pages/hrms/HrmsDashboardPage.tsx -> src/features/hrms/pages/HrmsDashboardPage.tsx
src/pages/hrms/LeavePage.tsx -> src/features/hrms/pages/LeavePage.tsx
src/pages/platform-admin/BillingPage.css -> src/features/platform-admin/pages/BillingPage.css
src/pages/platform-admin/BillingPage.tsx -> src/features/platform-admin/pages/BillingPage.tsx
src/pages/platform-admin/CompaniesPage.tsx -> src/features/platform-admin/pages/CompaniesPage.tsx
src/pages/platform-admin/CompanyDetailPage.tsx -> src/features/platform-admin/pages/CompanyDetailPage.tsx
src/pages/platform-admin/ModulesPage.tsx -> src/features/platform-admin/pages/ModulesPage.tsx
src/pages/platform-admin/OverviewPage.tsx -> src/features/platform-admin/pages/OverviewPage.tsx
src/pages/platform-admin/PlatformAdminPages.css -> src/features/platform-admin/pages/PlatformAdminPages.css
src/routes/GuestRoute.tsx -> src/app/routes/GuestRoute.tsx
src/routes/ProtectedPermissionRoute.tsx -> src/app/routes/ProtectedPermissionRoute.tsx
src/routes/ProtectedPlatformAdminRoute.tsx -> src/app/routes/ProtectedPlatformAdminRoute.tsx
src/routes/ProtectedRoute.tsx -> src/app/routes/ProtectedRoute.tsx
src/theme.css -> src/app/styles/theme.css
src/types/auth.ts -> src/features/auth/types.ts
src/types/authorization.ts -> src/features/authorization/types.ts
src/types/billing.ts -> src/features/billing/types.ts
src/types/company.ts -> src/features/companies/types/company.ts
src/types/companyModules.ts -> src/features/modules/types.ts
src/types/hrms.ts -> src/features/hrms/types.ts
src/types/invitations.ts -> src/features/members/types/invitations.ts
src/types/memberships.ts -> src/features/members/types/memberships.ts
src/types/notifications.ts -> src/features/notifications/types.ts
src/types/onboarding.ts -> src/features/companies/types/onboarding.ts
src/types/platformAdmin.ts -> src/features/platform-admin/types.ts
src/utils/companySession.ts -> src/shared/utils/companySession.ts
src/utils/notifications.ts -> src/features/notifications/utils.ts
src/utils/onboardingRoute.ts -> src/features/companies/onboardingRoute.ts
src/utils/useLinkedRecord.ts -> src/features/hrms/useLinkedRecord.ts
~~~

</details>

- The mapping specified 91 moves. The roadmap estimated 90. Its five batches were applied as filesystem moves with import specifier edits, preserving the existing Git index and import order.
- All mapped source files moved whole. Relative import specifiers changed in 64 files, including the original entry point. There were zero splits and zero new source files. The entry point stayed at src/main.tsx. The unused assets stayed at src/assets/, and PermissionGate moved to its mapped authorization component directory.
- The application layer owns App, the workspace shells, the four route guards and the global styles. The ten feature directories own their existing pages, APIs, types and feature-specific components. Company onboarding and HRMS retain feature-local layouts.
- Shared contains the Axios client, company-session utility, ConfirmDialog and PasswordInput. Shared has no imports into a feature or App. Features have no imports into App.

## Dependency checks

All 247 local import references resolve to the same logical files with exact filename case. Graph traversal found zero file-level cycles before and after and preserved reference order. The approved page-level exception is DashboardPage embedding HrmsDashboardPage. The other direct cross-feature imports are APIs, types, contexts, utilities or components.

| Feature | Direct feature dependencies |
|---|---|
| auth | companies, members, platform-admin |
| authorization | auth, members |
| billing | None |
| companies | auth, authorization, modules |
| dashboard | auth, authorization, hrms, members, modules |
| hrms | auth, authorization, modules |
| members | auth, authorization |
| modules | auth, authorization, billing |
| notifications | authorization |
| platform-admin | None |

This table summarizes imports from distinct files within each feature. A bidirectional relationship in the table can represent separate file paths with an acyclic import graph.

## Route, API and provider comparison

The source check compared every original file to its mapped counterpart at byte level after substituting the approved relative import specifiers. The import graph independently verified the module behind each specifier. This covered JSX, CSS, API calls, payload construction, response and error handling, selectors, navigation, hooks and inline comments.

- **Routes.** All 39 declared paths matched in order, including the wildcard. App's route and redirect JSX, its nesting, layout and guard selection, and every navigation and query parameter consumer matched. The parameterized paths are /platform-admin/companies/:id, /hrms/employees/:id and /workspace-modules/:moduleKey. The complete ordered paths follow.

~~~text
/login
/register
/forgot-password
/accept-invitation
/registration-success
/verify-email
/reset-password
/companies
/company-setup
/workspace-setup
/platform-admin
/platform-admin/overview
/platform-admin/companies
/platform-admin/companies/:id
/platform-admin/modules
/platform-admin/billing
/platform-admin/notifications
/platform-admin/notifications/settings
/dashboard
/modules
/roles
/users
/company-details
/billing
/hrms
/hrms/employees
/hrms/employees/:id
/hrms/attendance
/hrms/attendance/manage
/hrms/leave
/hrms/leave/manage
/hrms/leave/approvals
/workspace-modules/hrms
/notifications
/settings/notifications
/profile
/workspace-modules/:moduleKey
/
*
~~~

- **Authentication and permissions.** AuthContext, PermissionContext, PermissionGate, all four route guards and auth API logic matched. This covers the memory-resident access token, refresh coalescing and retries, cookies and CSRF, Google OAuth configuration, session restoration before publishing the user, company scoping, guest exceptions and permission-denied handling.
- **Provider composition.** StrictMode, BrowserRouter, GoogleOAuthProvider, AuthProvider, PermissionProvider and App remain nested in that order. The company shell mounts NotificationProvider keyed by company ID, and the platform shell mounts it with platform scope. The import graph points each consumer to the same context or Axios module it previously used.
- **HTTP integrations.** The Axios module, feature API modules and inline requests matched outside import specifiers. Endpoint literals and templates, HTTP methods, headers, bodies, query parameters, error paths, refresh interceptors and Razorpay checkout initialization remain the same in source.
- **Notifications.** Scope and ticket construction, the WebSocket URL, event handling and permission-change dispatch, unread updates, capped exponential reconnect, 25-second ping, 30-second polling fallback and cleanup matched in source.
- **Query and state.** The current dependency manifest, lockfile and source have no TanStack Query integration. Existing React state, effects, refresh triggers and mutation handling matched.
- **Configuration.** Package dependencies, lockfile, scripts, Vite and TypeScript configuration, public files and HTML entry point match byte for byte. The Vite env references remain VITE_GOOGLE_CLIENT_ID, VITE_API_BASE_URL and VITE_WS_BASE_URL. TypeScript includes src recursively. Vite follows the existing imports. The project uses CSS imports and has no Tailwind scanning configuration, dynamic imports or import.meta.glob discovery.

## Frontend validation

| Check | Before | After |
|---|---|---|
| TypeScript noEmit and project-reference build | Passed | Passed |
| Configured Oxlint | 33 warnings, 0 errors | Same diagnostics after file path normalization |
| Configured production build | Passed | Passed in all five batches |
| Production styles | 126.76 kB CSS, 21.17 kB gzip | Byte-for-byte match in all five batches |
| Existing automated frontend tests | No script, test files or test tooling | Same |

The baseline lint warnings comprise 26 React effect updates, 4 hook dependency diagnostics and 3 Fast Refresh export diagnostics. Vite reported its existing 500 kB chunk advisory for the 551.08 kB JS bundle. Intermediate builds can emit elapsed-time advisories under concurrent load. PowerShell blocked the npm.ps1 and npx.ps1 shims, so validation used their installed CMD shims and the local TypeScript executable.

The complete production output matched by SHA-256, including the CSS cascade, JavaScript bundle, HTML and public SVGs.

| Output file | SHA-256 before and after |
|---|---|
| assets/index-CstdFcAO.js | 7d6d5015181ab5ba9795e7e4df4bbe345d9ff25081efb71912d6851ee3e35aea |
| assets/index-DjakK7Bv.css | 00edf7ce068cd86310b62907e47be715ae1610b1eaa0a461c3d877c6b1396356 |
| favicon.svg | 61bc9a161de58248288e6905425d7180f0624c2865007b97d763fdac12043a66 |
| icons.svg | b45fa506195cfcdef406ba9f0c77b36ddc1a7c224040926ec70abc2fdea7b93a |
| index.html | fc13349b403b710c782c3354f6b930a60fa637ec1953a11eab45f4f0a8781d3c |

## Browser validation

Isolated headless Chrome ran against both saved production builds. HTTP requests were intercepted and answered by disposable fixtures.

| Smoke group | Before and after |
|---|---|
| Account pages and redirects | All 10 checks passed, including login and registration views, password screens, invitation entry, guest redirects, authenticated guest restrictions, company setup and platform denial. |
| Signed-in workflows | Both builds submitted registration and login, selected the company, displayed the dashboard, enforced a missing permission, opened user and role management, company billing and notifications, reached platform administration pages and logged out. The protected route redirected to login after logout. |
| Enabled HRMS and workspace pages | All 14 checks passed on each build. The fixture allowed HRMS, and Chrome reached the employee directory, leave requests, leave approvals and attendance. Both builds opened the workspace module and notification preferences pages. |

Across the three groups, all 46 comparisons reached the same final URL, and each group produced the same set of observed HTTP methods and URLs across builds. Navigation timing affected individual request counts in the interception logs. The sampled computed styles and element bounds matched in all 10 account checks and all 14 enabled-workspace checks. The enabled-workspace comparison recorded zero console errors or runtime exceptions on either build.

The initial signed-in fixture denied HRMS access because it had no installed module and supplied incomplete data for some pages. It produced the same two render exceptions on both builds. The enabled fixture resolved the workspace module and HRMS page coverage. One early comparison also logged Chrome interception cancellations while navigating. No new application failure was found.

Browser coverage includes form submission against fixtures, route guards, and representative administration, billing, notification and HRMS read paths. Live Google OAuth, email delivery, Razorpay checkout and payment, a live notification socket and its timed polling fallback, and administrative or HRMS data mutations were outside browser coverage. The frontend source comparison and backend tests cover the associated code paths within their respective scopes. No real emails or payments were sent.

## Backend compatibility

- Django system check passed with zero issues. The migration check reported no changes detected.
- PostgreSQL used its local default tablespace on C:, with 23.95 GiB free before setup. No database matched Django's test target before the run. Django completed all 395 tests in 3111.899 seconds with zero skips. The ordered test ID snapshot matched the Phase 10 baseline.
- The before and after snapshots matched the approved Phase 9 contract. All 100 ordered REST routes, view names, methods, authentication and permission metadata matched. Both plugin manifests and entry points, the notification WebSocket route, Celery task registrations and Beat schedule also matched.
- All backend, package and plugin working-tree file hashes matched the pre-move capture, including the files added or changed in earlier phases.

## Existing issues and scope decisions

Billing P16, unscheduled subscription expiry, existing API response text, the P14 onboarding type gap and existing lint findings remain deferred under D6. D1, D3, D4 and D5 were retained. No newly discovered application defect was established by the automated checks.

The exact file mapping took precedence over the roadmap's estimate of 90. The phase used five validation batches in the unstaged working tree. The phase has the browser coverage described above and static preservation checks for the remaining workflows.

## Git and planning

Branch feat/real-time remains at ab0d5b5. Git shows 91 frontend source deletions, 91 corresponding untracked destinations and one modified entry point because the moves were left unstaged. The frontend configuration and dependencies are identical. The prior work remains in the working tree. The phase made no commits or pushes.

- [Approved file mapping](03-file-migration-mapping.md#12-frontend)
- [Roadmap](05-implementation-roadmap.md#phase-10--frontend)
- [Validation plan](06-validation-and-acceptance-plan.md#phase-10-validation-results)
