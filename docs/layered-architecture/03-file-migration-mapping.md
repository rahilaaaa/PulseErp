# 03 – File Migration Mapping

The final per-file reconciliation is in [Phase 11 final verification](08-final-architecture-verification.md). The HRMS test relocation was deferred under D3, Common was retained under D4, and Phase 10 applied the exact 91-move mapping.

Paths in each table are relative to the **Base** above it. "Same" means the path does not change. Moves use `git mv` so history is kept. New package `__init__.py` files are empty and are listed below each table.

Actions: **Keep unchanged**, **Move**, **Rename**, **Split by responsibility**, **Extract existing logic**, **Update imports or configuration**, **Remove only if verified redundant or unused**.

**(new name)** marks a function that holds code which today sits inline in a view or is repeated. No other code is new. Module-level `logger` and `User` definitions go to whichever new file uses them.

## 1. Backend project files

Base: `backend/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `manage.py`, `requirements.txt`, `templates/emails/*` | Same | Keep unchanged | Framework files | None |
| `config/__init__.py`, `config/asgi.py`, `config/celery.py`, `config/urls.py`, `config/wsgi.py` | Same | Keep unchanged | Every app path they name (`apps.X.urls`, `consumers`, `tasks`) stays in place | None |
| `config/settings.py` | Same | Keep unchanged | `apps.common` stays (D4 deferred) | None |
| `apps/__init__.py` | Same | Keep unchanged | Package marker | None |
| `apps/__pycache__/__init__.cpython-314.pyc`, `celerybeat-schedule` | Same | Keep unchanged | Generated files that are committed. Untracking them is cleanup, deferred (D5) | None |

## 2. accounts

Base: `backend/apps/accounts/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `__init__.py`, `admin.py`, `apps.py`, `migrations/*` | Same | Keep unchanged | Django files | None |
| `models.py` | Same | Keep unchanged | `0001_initial` imports `apps.accounts.models.UserManager` | None |
| `urls.py` | Same | Update imports or configuration | `views.*` → `controllers.*` | Low |
| `views.py` | Same | Keep unchanged | Three-line stub, shadowed by the `views/` package today. After the move it is an inert file. Removal deferred (D5) | Low |
| `views/__init__.py`, `views/csrf.py`, `views/email_verification.py`, `views/login.py`, `views/logout.py`, `views/profile.py`, `views/registration.py`, `views/token_refresh.py` | `controllers/` + same file name | Move | Layer name | Low |
| `views/google_login.py` | `controllers/google_login.py` | Move | Layer name. The `transaction.atomic()` block around `get_or_create_google_user` stays where it is | Medium: many patch strings name this path |
| `views/password_reset.py` | `controllers/password_reset.py` (`ForgotPasswordView`, `ResetPasswordView`); `serializers/password_reset.py` (`ForgotPasswordSerializer`, `ResetPasswordSerializer`) | Split by responsibility | Serializers are defined in a view file | Low |
| `serializers/__init__.py`, `serializers/google_login.py`, `serializers/login.py`, `serializers/profile.py`, `serializers/registration.py` | Same | Keep unchanged | Already organised | None |
| `serializers/token_refresh.py` | Same | Keep unchanged | Security-sensitive; the order of its checks and the rotation must not change | None |
| `services/__init__.py`, `services/auth_cookies.py`, `services/email_verification.py`, `services/google_account.py` | Same | Keep unchanged | Already organised | None |
| `services/registration.py`, `services/password_reset.py` | Same | Update imports or configuration | The email senders move | Low |
| `services/google_auth.py` | `integrations/google_auth.py` | Move | Calls Google | Medium: patched in tests |
| `services/email_sender.py`, `services/password_reset_email.py` | `integrations/` + same file name | Move | Send email | Low |
| `tests.py` | `tests/test_google_account.py` | Rename | `tests.py` and `tests/` cannot coexist; update imports and patch strings | Medium |
| `test_google_login_api.py` | `tests/test_google_login_api.py` | Move | Update patch strings | Medium |

New package files: `integrations/__init__.py`, `tests/__init__.py`.

Phase 2 followed this mapping. The nine view modules and their package marker moved to `controllers/`. The three adapters moved to `integrations/`, and both test files moved to `tests/` with their test names and assertions intact. The two password reset serializers moved into `serializers/password_reset.py`. The root `views.py` stub was retained under D5, resolving the earlier conflict between this table and the roadmap. Imports and test patch targets were updated entirely within Accounts. See [Phase 2 validation](06-validation-and-acceptance-plan.md#phase-2-validation-results).

## 3. companies

Base: `backend/apps/companies/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `__init__.py`, `admin.py`, `apps.py`, `models.py`, `permissions.py`, `migrations/*` | Same | Keep unchanged | Already organised | None |
| `serializers/__init__.py`, `serializers/company.py`, `serializers/onboarding.py` | Same | Keep unchanged | Already organised | None |
| `urls.py` | Same | Update imports or configuration | New controller modules | Low |
| `views.py` | `controllers/profile.py` (`CompanyProfileView`); `controllers/onboarding.py` (`CompanyOnboardingSetupView`, `CompanyOnboardingStatusView`, `CompanyOnboardingCompleteView`) | Split by responsibility | Two responsibilities. The status view keeps its step selection because it only shapes a read response | Low |
| `views.py`: atomic block in `CompanyOnboardingSetupView.post` | `services.py`: `create_company_for_user`, `UserAlreadyHasCompany` **(new names)** | Extract existing logic | Locking, company, owner membership and role provisioning are business logic. The exception lets the controller return the same 409 body | High: user-row lock, transaction |
| `services.py` | Same | Extract existing logic | Keeps `complete_company_onboarding` and receives the function above | Low |
| `tests.py` | Same | Keep unchanged | Holds the company setup characterization tests added in Phase 1 | None |

New package files: `controllers/__init__.py`.

In Phase 3, the setup transaction moved into `create_company_for_user`. The conflict exits the transaction normally before `UserAlreadyHasCompany` reaches the controller. The lock, membership check, writes and role provisioning remain in their original order. The seven Phase 1 tests were retained and one setup rollback characterization test was added before extraction.

## 4. memberships

Base: `backend/apps/memberships/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `__init__.py`, `admin.py`, `apps.py`, `models.py`, `migrations/*` | Same | Keep unchanged | Django files | None |
| `urls.py` | Same | Update imports or configuration | New controller modules | Low |
| `views.py` | `controllers/context.py` (`MyCompaniesView`, `CompanyContextView`) | Rename | Layer name | Low |
| `selection_views.py` | `controllers/selection.py` (`ActiveCompanyView`) | Move | Layer name. Imports `SUSPENDED_MEMBERSHIP_MESSAGE` from `permissions/company_access.py` instead of keeping an identical copy | Medium: issues company tokens |
| `management_views.py` | `controllers/management.py` (`CompanyMemberListView`, `CompanyMemberDetailView`); `repositories.py` (`company_member_queryset`) | Split by responsibility | The query is not HTTP code | Low |
| `management_views.py`: body of `CompanyMemberDetailView.perform_update` | `services/members.py`: `update_company_member` **(new name)** | Extract existing logic | Locking, self-edit guard, protected-role guard, role replacement, status change and events are business logic | High: locks, guards, events |
| `selection_views.py` and `permissions/company_access.py`: identical membership lookup | `repositories.py`: `get_membership_with_company` **(new name)** | Extract existing logic | Same query twice: `select_related("company")`, filter by user and company, `.first()` | High: every tenant request uses it |
| `services.py` | `services/access_tokens.py` (`create_company_access_token`) | Rename | `services` becomes a package | Low |
| `serializers.py` | `serializers/context.py` (`CompanyMembershipSerializer`) | Rename | One package for the three existing files | Low |
| `selection_serializers.py` | `serializers/selection.py` (`CompanySelectionSerializer`) | Move | Same | Low |
| `management_serializers.py` | `serializers/management.py` (`AssignedRoleSerializer`, `CompanyMemberSerializer`, `UpdateCompanyMemberSerializer`) | Move | Same | Low |
| `permissions/__init__.py` | Same | Keep unchanged | Holds an older `HasActiveCompany` that nothing imports and that lacks the suspended-member response. Removal deferred (D5); recorded for cleanup | Medium: a future import would weaken checks |
| `permissions/company_access.py` | Same | Extract existing logic | The lookup calls the repository. Path and class name stay because plugins import them | High |
| `permissions/company_management.py` | Same | Keep unchanged | Already organised | None |
| `tests.py` | Same | Keep unchanged | One file of API-level tests with no patched paths | None |

New package files: `controllers/__init__.py`, `serializers/__init__.py`, `services/__init__.py`.

In Phase 3, the membership update transaction moved whole into `services/members.py`. The service binds the validated serializer to the locked membership before saving, so the controller serializes the updated instance. Both tenant lookups use the existing user-and-company query in `repositories.py`. Callers and plugins continue using `permissions.company_access.HasActiveCompany`. The legacy class in `permissions/__init__.py` stays under D5.

## 5. authorization

Base: `backend/apps/authorization/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `__init__.py`, `admin.py`, `apps.py`, `models.py`, `migrations/*`, `permissions.py`, `serializers.py` | Same | Keep unchanged | A test also loads `migrations.0004_normalize_hrms_permissions` by path | None |
| `access.py`, `catalog.py` | Same | Keep unchanged | Imported by the HRMS plugin; `catalog.py` is loaded with settings | None |
| `urls.py` | Same | Update imports or configuration | New controller modules | Low |
| `views.py` | `controllers/roles.py` (`CompanyRoleListCreateView`, `CompanyRoleDetailView`, `ReplaceCompanyRolePermissionsView`); `controllers/permissions.py` (`PermissionListView`) | Split by responsibility | Roles and the permission catalog are separate. The atomic view methods keep their decorators | Low |
| `views.py`: three copies of the role query | `repositories.py`: `company_roles_with_permissions` **(new name)** | Extract existing logic | Callers add their own `order_by("name")` or `pk` filter | Medium: tenant filter |
| `views.py`: body of `PermissionListView.get_queryset` | `repositories.py`: `active_permissions_for_modules` **(new name)** | Extract existing logic | Filter by enabled modules and optional `module_key` | Medium: visibility rule |
| `services.py` | `services/permission_registration.py` (`register_permissions`, `register_plugin_permissions`); `services/roles.py` (`assign_permissions_to_role`, `remove_permissions_from_role`, `update_company_role`, `replace_role_permissions`, `delete_company_role`); `services/membership_roles.py` (`replace_membership_roles`) | Split by responsibility | 585 lines with three responsibilities | Medium: callers in other modules |
| `provisioning.py` | `services/provisioning.py` (`SYSTEM_ROLE_DEFINITIONS`, `provision_company_system_roles`) | Move | It is a service; only `companies` calls it | Medium |
| `management/__init__.py`, `management/commands/__init__.py`, `management/commands/sync_system_role_permissions.py` | Same | Keep unchanged | Django finds commands here | None |
| `management/commands/seed_core_permissions.py`, `management/commands/sync_plugin_permissions.py` | Same | Update imports or configuration | `services` → `services.permission_registration`. Patch strings name the command module, so they stay valid | Low |
| `tests/test_access.py`, `tests/test_drf_permissions.py`, `tests/test_plugin_permission_sync.py`, `tests/test_role_api.py`, `tests/test_role_serializers.py` | Same | Keep unchanged | They use paths that stay | None |
| `tests/test_hrms_permissions.py`, `tests/test_membership_role_services.py`, `tests/test_permission_registration.py`, `tests/test_role_permission_services.py` | Same | Update imports or configuration | They import from `services` | Low |
| `tests/test_module_permission_visibility.py` | Same | Update imports or configuration | It imports from `company_modules.services` (Phase 5) | Low |

New package files: `controllers/__init__.py`, `services/__init__.py`. `tests/__init__.py` was added in Phase 1 (D2).

Phase 4 used these paths. The role repository supplies the shared tenant query and preserves each caller's ordering or role lookup. The permission catalog controller still gets enabled module keys through `company_modules.services` until Phase 5. Companies, Memberships, Company Modules and the authorization commands import the moved functions from their service submodules. Plugin-facing `access.py` and `catalog.py` retain their paths and contents.

## 6. invitations

Base: `backend/apps/invitations/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `__init__.py`, `admin.py`, `apps.py`, `models.py`, `migrations/*`, `permissions.py`, `serializers.py` | Same | Keep unchanged | Already organised | None |
| `urls.py` | Same | Update imports or configuration | New controller modules | Low |
| `views.py` | `controllers/management.py` (`CompanyInvitationListCreateView`, `ResendInvitationView`, `RevokeInvitationView`); `controllers/acceptance.py` (`ValidateInvitationView`, `AcceptInvitationView`, `AcceptNewUserInvitationView`) | Split by responsibility | Company-side and invitee-side endpoints. The create path keeps sending its email from the controller with `on_commit` | Medium |
| `views.py`: atomic block in `ValidateInvitationView.get` | `services/acceptance.py`: `validate_invitation` **(new name)** | Extract existing logic | Locks the invitation and may expire it. The "expired" error must still be raised after the block commits | High |
| `views.py`: atomic block in `RevokeInvitationView.patch` | `services/management.py`: `revoke_invitation` **(new name)** | Extract existing logic | Returns the invitation and whether it had expired; the controller keeps both responses | High |
| `views.py`: query in `CompanyInvitationListCreateView.get` | `repositories.py`: `company_invitations` **(new name)** | Extract existing logic | Tenant-scoped query with prefetch | Low |
| `views.py` and `services.py`: three identical locked lookups | `repositories.py`: `lock_invitation_by_token_hash` **(new name)** | Extract existing logic | Same query in validate, accept, and register-and-accept | High: locking |
| `services.py` | `services/tokens.py` (`generate_invitation_token`, `hash_invitation_token`); `services/management.py` (`MAX_INVITATION_RESENDS`, `RESEND_WINDOW`, `_get_invitation_custom_roles`, `create_invitation`, `resend_invitation`); `services/acceptance.py` (`accept_invitation`, `register_and_accept_invitation`); `integrations.py` (`INVITATION_EXPIRY_DAYS`, `send_invitation_email`) | Split by responsibility | 766 lines. `management.py` imports `INVITATION_EXPIRY_DAYS`, which the email text also uses; `acceptance.py` imports `_get_invitation_custom_roles` | High |
| `tests.py` | Same | Update imports or configuration | Patch strings: `views.send_invitation_email` → `controllers.management.send_invitation_email`; `services.send_invitation_email` → `services.management.send_invitation_email` | Medium |

New package files: `controllers/__init__.py`, `services/__init__.py`.

Phase 4 moved the validation and revocation transactions into the planned service modules. Validation raises the expired error after leaving its atomic block. Revocation returns the invitation and expired flag after its atomic block, and the controller builds the original response. The shared token lookup evaluates with `.first()` inside each caller's transaction. The email adapter and both existing `on_commit` registrations were preserved, and the Notifications tests import the moved acceptance and token functions from their new paths.

## 7. plugin_manager

Base: `backend/apps/plugin_manager/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `__init__.py`, `apps.py`, `bootstrap.py`, `discovery.py`, `exceptions.py`, `models.py`, `registry.py`, `services.py`, `validators.py`, `migrations/*`, `tests/*` | Same | Keep unchanged | Already single-purpose files; several run while settings load | None |

## 8. company_modules

Base: `backend/apps/company_modules/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `__init__.py`, `admin.py`, `apps.py`, `models.py`, `migrations/*`, `serializers.py`, `permissions.py` | Same | Keep unchanged | `permissions.py` is imported by both plugins | None |
| `urls.py` | Same | Update imports or configuration | `views` → `controllers` | Low |
| `views.py` | `controllers.py` (all six views) | Rename | One responsibility, so one file | Low |
| `services.py` | `services/catalog.py` (`get_available_modules`); `services/lifecycle.py` (`ModuleNotAvailableError`, `_get_plugin_manifest`, `_get_authorized_membership`, `install_company_module`, `uninstall_company_module`, `enable_company_module`, `disable_company_module`); `repositories.py` (`get_company_modules`, `get_enabled_module_keys`, `is_module_installed`, `is_module_enabled`) | Split by responsibility | Listing, lifecycle and plain queries | High: billing calls install |
| `tests/__init__.py`, `tests/test_api.py` | Same | Keep unchanged | They use paths that stay | None |
| `tests/test_services.py`, `tests/test_plugin_access.py` | Same | Update imports or configuration | New service and repository paths | Low |
| `tests/test_hrms_*.py` | `plugins/hrms/src/pulse_plugin_hrms/tests/` + same file name | Move | Nine files, 63 tests of the plugin. Phase 8 (D3) | Medium: test discovery |

New package files: `services/__init__.py`.

Phase 5 left Plugin Manager intact and applied this split to Company Modules. The six views moved to `controllers.py` with their bodies intact. The catalog and lifecycle services and the four existing installation queries moved to the paths above. Billing payments and webhooks now import installation from `services.lifecycle`, and the authorization catalog controller imports enabled module keys from `repositories.py`. Both plugins still use `permissions.py`, and the 63 HRMS tests remain in Company Modules for Phase 8.

## 9. billing

Base: `backend/apps/billing/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `__init__.py`, `admin.py`, `apps.py`, `models.py`, `migrations/*`, `serializers.py`, `management/*`, `management/commands/*` | Same | Keep unchanged | Already organised | None |
| `urls.py` | Same | Update imports or configuration | Included twice; route names and order stay | Low |
| `views.py` | `controllers/pricing.py` (`PlatformAdminModulePricingListView`, `PlatformAdminModulePricingUpdateView`, `PlatformAdminBillingOverviewView`); `controllers/subscriptions.py` (`CompanySubscriptionListCreateView`, `RenewSubscriptionView`, `CancelSubscriptionView`); `controllers/payments.py` (`CreatePaymentOrderView`, `VerifyPaymentView`); `controllers/webhooks.py` (`RazorpayWebhookView`) | Split by responsibility | 485 lines with four responsibilities | High: webhook decorators and raw body |
| `views.py`: `_require_billing_admin` | `permissions.py`: `require_billing_admin` | Extract existing logic | Access rule, now shared by two files. It is still called at the same point in each view, so the order of errors is the same | Medium |
| `views.py`: `_validate_paid_module_checkout` | `services/pricing.py`: `validate_paid_module_checkout` | Extract existing logic | Business rule on module price | Medium |
| `gateways/__init__.py`, `gateways/razorpay.py` | `integrations/` + same file name | Rename | Layer name | Medium: the logger becomes `apps.billing.integrations.razorpay` |
| `services/__init__.py`, `services/entitlements.py`, `services/notifications.py`, `services/subscriptions.py` | Same | Keep unchanged | Already organised | None |
| `services/pricing.py` | Same | Extract existing logic | Receives `validate_paid_module_checkout` | Low |
| `services/payments.py`, `services/webhooks.py` | Same | Update imports or configuration | `RazorpayGateway` and `install_company_module` paths | Medium: payment flow |
| `tests/__init__.py`, `tests/test_entitlements.py`, `tests/test_webhooks.py` | Same | Keep unchanged | Their patch target `services.webhooks.install_company_module` stays valid | None |
| `tests/test_payments.py` | Same | Update imports or configuration | `gateways.razorpay` in the import, patch and `assertLogs` strings | Medium |
| `tests/test_pricing.py` | Same | Add characterization tests | The Phase 6 roadmap calls for tests of checkout rejection before extraction. The existing file also covers billing-admin denial before serializer validation. | Low |

New package files: `controllers/__init__.py`.

Phase 6 used these paths and extracted only the two approved helpers. Billing keeps its existing ORM queries in place, including locked queries within their existing services. Both Phase 5 imports of `install_company_module` stay at `company_modules.services.lifecycle`. The gateway diagnostics use the new integration logger name and the adapter source is unchanged.

## 10. notifications, platform_admin, common

### notifications

Base: `backend/apps/notifications/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `__init__.py`, `admin.py`, `apps.py`, `models.py`, `migrations/*`, `events.py`, `core_events.py`, `realtime.py`, `consumers.py`, `tasks.py` | Same | Keep unchanged | Fixed paths: ASGI import, Celery task name, event registry | None |
| `urls.py` | Same | Update imports or configuration | New controller modules | Low |
| `views.py` | `controllers/feed.py` (`feed_for`, `_feed_changed`, `WebSocketTicketView`, `FeedPagination`, `NotificationListView`, `UnreadCountView`, `MarkReadView`, `MarkUnreadView`, `MarkAllReadView`); `controllers/preferences.py` (`PREFERENCES_PERMISSION`, `PreferencesView`) | Split by responsibility | `feed_for` stays with its only callers because it is an access check as well as a query | Medium: tenant scope |
| `views.py`: `PreferenceItemSerializer` | `serializers.py` | Extract existing logic | Serializer defined in a view file | Low |
| `views.py`: `PreferencesView._payload` and the update loop in `put` | `services.py`: `preference_items`, `save_preferences` **(new names)** | Extract existing logic | Rules for mandatory events and defaults | Low |
| `serializers.py` | Same | Extract existing logic | Receives `PreferenceItemSerializer` | Low |
| `services.py` | Same | Extract existing logic | Receives the two functions. Plugins import this path and a test patches `services._after_commit`, so it stays one file | Low |
| `tests.py` | `tests/test_notifications.py` | Rename | `tests.py` and `tests/` cannot coexist; relative imports gain one dot | Low |
| `test_core_events.py` | `tests/test_core_events.py` | Move | `from .tests` becomes `from .test_notifications`, and other relative imports gain one dot. Its `invitations.services` import changes in Phase 4 | Low |

New package files: `controllers/__init__.py`, `tests/__init__.py`.

Phase 7 used these paths. The feed and ticket retain their shared access check and `request.feed_company_id` assignment. Preference access and event visibility stay in the controller, with payload assembly and ordered writes moved to `services.py`. No repository was introduced. Both relocated test files retain their original assertions and patch targets, with two dispatch characterization tests added before extraction. Phase 4's Invitation import updates remain in the relocated core-events test.

### platform_admin

Base: `backend/apps/platform_admin/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `__init__.py`, `admin.py`, `apps.py`, `models.py`, `migrations/*`, `pagination.py`, `permissions.py`, `serializers.py`, `tests/*` | Same | Keep unchanged | `permissions.py` is used by billing and notifications | None |
| `urls.py` | Same | Update imports or configuration | New controller modules; still includes `apps.billing.urls` | Low |
| `views.py` | `controllers/overview.py` (`PlatformAdminAccessView`, `PlatformAdminOverviewView`); `controllers/companies.py` (`PlatformAdminCompanyListView`, `PlatformAdminCompanyDetailView`, `PlatformAdminCompanyStatusView`); `controllers/modules.py` (`PlatformAdminModuleListView`, `PlatformAdminModuleCompaniesView`, `PlatformAdminModuleAvailabilityView`) | Split by responsibility | Query-parameter parsing stays in the controller | Low |
| `views.py`: save and event in `PlatformAdminCompanyStatusView.post` | `services.py`: `set_company_status` **(new name)** | Extract existing logic | Status write, transaction and event. The 400 responses stay in the controller | Medium |
| `views.py`: query in `PlatformAdminModuleCompaniesView.get_queryset` | `repositories.py`: `companies_with_module_installed` **(new name)** | Extract existing logic | A cross-tenant query becomes named and visible | Low |
| `services.py` | `repositories.py` (`get_platform_admin_companies_queryset`); `services.py` (`get_platform_admin_overview`, `get_platform_admin_modules`) | Split by responsibility | Only the first is a reusable query | Low |

New package files: `controllers/__init__.py`.

Phase 9 applied the Platform Admin source mapping. Five characterization tests were added to the existing test modules and passed before extraction. Common retained every file and its application registration under D4. See [Phase 9 validation results](06-validation-and-acceptance-plan.md#phase-9-validation-results).

### common

Base: `backend/apps/common/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `__init__.py`, `admin.py`, `apps.py`, `models.py`, `tests.py`, `views.py`, `migrations/__init__.py` | Same | Keep unchanged | Not removed (D4 deferred). No models, migrations or URLs depend on the app | None |

## 11. Plugins and packages

### HRMS

Base: `plugins/hrms/src/pulse_plugin_hrms/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `__init__.py`, `apps.py`, `plugin.py`, `models.py`, `permissions.py`, `migrations/*`, `templates/pulse_plugin_hrms/emails/*` | Same | Keep unchanged | Entry point, app label and template paths | None |
| `urls.py` | Same | Update imports or configuration | Every route keeps its order and name | High: `cancel/` must stay before `<str:action>/` |
| `urls.py`: `HRMSHomeView` | `controllers/dashboard.py` | Extract existing logic | View defined in the URL file | Low |
| `views.py` | `controllers/base.py` (`HRMSMethodMixin`, `CompanyScopedCrudMixin`, `AttendancePagination`, `_parse_date_filter`, `_employee_scope`); `controllers/employees.py` (`EmployeeCollectionView`, `EmployeeDetailView`, `MyEmployeeView`, `EligibleMembershipListView`, `LinkEmployeeMembershipView`); `controllers/organization.py` (`DepartmentListView`, `DepartmentDetailView`, `DesignationListView`, `DesignationDetailView`, `HolidayListView`, `HolidayDetailView`); `controllers/attendance.py` (`AttendanceSelfMixin`, `AttendanceCheckInView`, `AttendanceCheckOutView`, `AttendanceSelfView`, `AttendanceListView`, `AttendanceDetailView`, `AttendanceCorrectionView`, `AttendanceSummaryView`); `controllers/leave.py` (`LeaveTypeListView`, `LeaveTypeDetailView`, `LeavePolicyView`, `_current_leave_year`, `LeaveBalanceListView`, `LeaveBalanceMeView`, `LeaveRequestListView`, `LeaveReportingManagerListView`, `LeaveApprovalSummaryView`, `LeaveRequestDetailView`, `LeaveDecisionView`, `LeaveCancelView`); `controllers/dashboard.py` (`HRMSDashboardView`) | Split by responsibility | 630 lines covering six areas | Medium |
| `views.py`: `_attendance_scope`, `_leave_balance_queryset`, `_leave_request_scope` | `repositories.py`: `attendance_records_for`, `leave_balances_for`, `leave_requests_for` **(new names)** | Extract existing logic | They take `company` and the already-scoped employees instead of `request` | High: tenant and team scope |
| `views.py`: employee query repeated in `EmployeeCollectionView` and `EmployeeDetailView` | `repositories.py`: `employees_with_relations` **(new name)** | Extract existing logic | Same `select_related` query twice | Medium |
| `views.py`: balance loops in `LeaveBalanceListView` and `LeaveBalanceMeView` | `services/leave.py`: `ensure_leave_balances` **(new name)** | Extract existing logic | Writes inside `get_queryset` | Medium |
| `views.py`: "hr" and "team" totals in `HRMSDashboardView.get` | `services/dashboard.py`: `dashboard_team_sections` **(new name)** | Extract existing logic | Aggregation. The employee's own widgets stay in the controller because they use serializers | Medium: permission-dependent |
| `services.py` | `services/scope.py` (`authorized_employees`, `actor_employee_scope`); `services/employees.py` (`_same_company`, `validate_employee_relationships`, `create_employee`, `update_employee`, `link_employee_membership`); `services/attendance.py` (`company_timezone`, `attendance_date_for`, `_active_employee_for_membership`, `check_in_employee`, `check_out_employee`, `auto_checkout_open_sessions`, `_auto_checkout_one`, `correct_attendance`); `services/leave.py` (`get_leave_policy`, `leave_year_for`, `calculate_leave_duration`, `_balance_allowed`, `sync_leave_balance`, `_record_leave_history`, `submit_leave_request`, `_validate_reporting_manager`, `decide_leave_request`, `cancel_leave_request`); `services/dashboard.py` (`dashboard_leave_balances`) | Split by responsibility | 498 lines with five responsibilities | High: locks and transactions move as whole functions |
| `serializers.py` | `serializers/employees.py` (`EmployeeSerializer`, `EmployeeWriteSerializer`); `serializers/organization.py` (`DepartmentSerializer`, `DesignationSerializer`, `CompanyHolidaySerializer`); `serializers/attendance.py` (`AttendanceSerializer`, `AttendanceCorrectionSerializer`); `serializers/leave.py` (`LeaveTypeSerializer`, `LeavePolicySerializer`, `LeaveBalanceSerializer`, `LeaveRequestSerializer`, `LeaveRequestCreateSerializer`, `LeaveDecisionSerializer`) | Split by responsibility | Matches the controllers | Low |
| `notifications.py` | Same, keeping every other function in this file (`people helpers`, `leave_submitted`, `leave_decided`, `leave_cancelled`, `attendance_corrected`, `manager_assigned`, `holiday_announced`, `schedule_*`, `_queue_after_commit`, `logger`, `HR_APPROVER_PERMISSION`); `repositories.py` (`load_leave_request`) | Split by responsibility | The rest builds and queues messages. Its lazy imports of `tasks` stay lazy | Medium |
| `tasks.py` | Same | Update imports or configuration | Task names depend on this path, so the file does not move. The lazy import becomes `services.attendance` | Medium |

New package files: `controllers/__init__.py`, `services/__init__.py`, `serializers/__init__.py`, `tests/__init__.py` (Phase 8, D3).

HRMS test updates: `"pulse_plugin_hrms.services.timezone.now"` → `"pulse_plugin_hrms.services.attendance.timezone.now"`. Tests import the auto-checkout service from `services.attendance` and leave mutations from `services.leave`.

Phase 8 applied the source mapping above. The D3 discovery probe found the proposed package only with an explicit plugin label, so the nine test modules and their original IDs stay under Company Modules. Phase 8 added coverage for dashboard scope and attendance counts and for the leave-balance list at a company-local leave-year boundary. See [Phase 8 validation results](06-validation-and-acceptance-plan.md#phase-8-validation-results).

### Other plugin and package files

Base: `./`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `plugins/hrms/pyproject.toml`, `plugins/project-management/pyproject.toml`, `plugins/project-management/src/pulse_plugin_project_management/*` | Same | Keep unchanged | The editable install finds new HRMS subpackages without changes | None |
| `packages/pulse-plugin-sdk/pyproject.toml`, `packages/pulse-plugin-sdk/src/pulse_plugin_sdk/*` | Same | Keep unchanged | Stable contract | None |
| `plugins/*/src/*.egg-info/*`, `packages/*/src/*.egg-info/*` | Same | Keep unchanged | Generated but committed. Deleting them could affect plugin discovery, so they are left alone | None |
| `.gitignore`, `README.md` | Same | Keep unchanged | Out of scope | None |

## 12. Frontend

Base: `frontend/`

| Existing path | Proposed path | Action | Reason | Risk |
|---|---|---|---|---|
| `.gitignore`, `.oxlintrc.json`, `README.md`, `index.html`, `package.json`, `package-lock.json`, `tsconfig*.json`, `vite.config.ts`, `public/*` | Same | Keep unchanged | `index.html` still loads `/src/main.tsx` | None |
| `src/main.tsx` | Same | Update imports or configuration | Statement order stays: App, contexts, `index.css`, `theme.css` | Medium: CSS order |
| `src/App.tsx` | `src/app/App.tsx` | Move | Import statement order stays | Medium: CSS order |
| `src/App.css` | `src/app/App.css` | Move | Content unchanged | Medium: CSS order |
| `src/index.css`, `src/theme.css` | `src/app/styles/` + same file name | Move | Content unchanged | Medium: CSS order |
| `src/layouts/DashboardLayout.tsx`, `src/layouts/PlatformAdminLayout.tsx`, `src/layouts/PlatformAdminLayout.css` | `src/app/layouts/` + same file name | Move | Application shells that use several features | Low |
| `src/layouts/OnboardingLayout.tsx`, `src/layouts/OnboardingLayout.css` | `src/features/companies/layouts/` + same file name | Move | Company onboarding only | Low |
| `src/layouts/HrmsLayout.tsx`, `src/layouts/HrmsLayout.css` | `src/features/hrms/layouts/` + same file name | Move | HRMS only | Low |
| `src/routes/*.tsx` | `src/app/routes/` + same file name | Move | Four guards used only by `App.tsx` | Medium: access guards |
| `src/api/axios.ts` | `src/shared/api/axios.ts` | Move | Must stay one module: it holds the access token and the refresh in progress | Medium |
| `src/utils/companySession.ts` | `src/shared/utils/companySession.ts` | Move | Used by `axios.ts` | Low |
| `src/components/ConfirmDialog.tsx`, `src/components/PasswordInput.tsx` | `src/shared/components/` + same file name | Move | No feature dependency | Low |
| `src/api/auth.ts` | `src/features/auth/api.ts` | Move | Feature folder | Low |
| `src/types/auth.ts` | `src/features/auth/types.ts` | Move | Feature folder | Low |
| `src/contexts/AuthContext.tsx` | `src/features/auth/AuthContext.tsx` | Move | Feature folder | Medium: provider order |
| `src/components/GoogleAuthSection.tsx`, `src/components/ProfileDropdown.tsx` | `src/features/auth/components/` + same file name | Move | Both depend on AuthContext | Low |
| `src/pages/LoginPage.tsx`, `src/pages/RegisterPage.tsx`, `src/pages/RegistrationSuccessPage.tsx`, `src/pages/VerifyEmailPage.tsx`, `src/pages/ForgotPasswordPage.tsx`, `src/pages/ResetPasswordPage.tsx`, `src/pages/ProfilePage.tsx` | `src/features/auth/pages/` + same file name | Move | Feature folder | Low |
| `src/api/authorization.ts` | `src/features/authorization/api.ts` | Move | Feature folder | Low |
| `src/types/authorization.ts` | `src/features/authorization/types.ts` | Move | Feature folder | Low |
| `src/contexts/PermissionContext.tsx` | `src/features/authorization/PermissionContext.tsx` | Move | Feature folder | Medium: provider order |
| `src/pages/RolesPage.tsx`, `src/pages/RolesPage.css` | `src/features/authorization/pages/` + same file name | Move | Feature folder | Low |
| `src/api/companies.ts` | `src/features/companies/api.ts` | Move | Feature folder | Low |
| `src/types/company.ts`, `src/types/onboarding.ts` | `src/features/companies/types/` + same file name | Move | Feature folder | Low |
| `src/utils/onboardingRoute.ts` | `src/features/companies/onboardingRoute.ts` | Move | Company onboarding only | Low |
| `src/pages/CompanySelectPage.tsx`, `src/pages/CompanySetupPage.tsx`, `src/pages/CompanyDetailsPage.tsx`, `src/pages/WorkspaceSetupPage.tsx` | `src/features/companies/pages/` + same file name | Move | Feature folder | Low |
| `src/api/memberships.ts`, `src/api/invitations.ts` | `src/features/members/api/` + same file name | Move | Feature folder | Low |
| `src/types/memberships.ts`, `src/types/invitations.ts` | `src/features/members/types/` + same file name | Move | Feature folder | Low |
| `src/pages/UsersPage.tsx`, `src/pages/AcceptInvitationPage.tsx` | `src/features/members/pages/` + same file name | Move | Feature folder | Low |
| `src/api/companyModules.ts` | `src/features/modules/api.ts` | Move | Feature folder | Low |
| `src/types/companyModules.ts` | `src/features/modules/types.ts` | Move | Feature folder | Low |
| `src/pages/ModulesPage.tsx`, `src/pages/ModuleLandingPage.tsx` | `src/features/modules/pages/` + same file name | Move | The Razorpay checkout stays inside `ModulesPage` | Low |
| `src/api/billing.ts` | `src/features/billing/api.ts` | Move | Feature folder | Low |
| `src/types/billing.ts` | `src/features/billing/types.ts` | Move | Feature folder | Low |
| `src/pages/BillingPage.tsx`, `src/pages/BillingPage.css` | `src/features/billing/pages/` + same file name | Move | Feature folder | Low |
| `src/api/notifications.ts` | `src/features/notifications/api.ts` | Move | Feature folder | Low |
| `src/types/notifications.ts` | `src/features/notifications/types.ts` | Move | Feature folder | Low |
| `src/utils/notifications.ts` | `src/features/notifications/utils.ts` | Move | Feature folder | Low |
| `src/contexts/NotificationContext.tsx` | `src/features/notifications/NotificationContext.tsx` | Move | Feature folder | Medium: WebSocket lifecycle |
| `src/components/notifications/*` | `src/features/notifications/components/` + same file name | Move | Bell, item and their CSS | Low |
| `src/pages/NotificationsPage.tsx`, `src/pages/NotificationPreferencesPage.tsx` | `src/features/notifications/pages/` + same file name | Move | Feature folder | Low |
| `src/pages/DashboardPage.tsx` | `src/features/dashboard/pages/DashboardPage.tsx` | Move | Uses several features; embeds the HRMS dashboard | Low |
| `src/api/hrms.ts` | `src/features/hrms/api.ts` | Move | Feature folder | Low |
| `src/types/hrms.ts` | `src/features/hrms/types.ts` | Move | Feature folder | Low |
| `src/utils/useLinkedRecord.ts` | `src/features/hrms/useLinkedRecord.ts` | Move | Only HRMS pages use it | Low |
| `src/pages/hrms/EmployeeForm.tsx` | `src/features/hrms/components/EmployeeForm.tsx` | Move | A component, not a page | Low |
| `src/pages/hrms/AttendancePage.tsx`, `src/pages/hrms/EmployeeProfilePage.tsx`, `src/pages/hrms/EmployeesPage.tsx`, `src/pages/hrms/EmployeesPage.css`, `src/pages/hrms/HrAttendancePage.tsx`, `src/pages/hrms/HrLeaveApprovalsPage.tsx`, `src/pages/hrms/HrLeavePage.tsx`, `src/pages/hrms/HrmsDashboardPage.tsx`, `src/pages/hrms/LeavePage.tsx` | `src/features/hrms/pages/` + same file name | Move | Feature folder | Low |
| `src/api/platformAdmin.ts` | `src/features/platform-admin/api.ts` | Move | Feature folder | Low |
| `src/types/platformAdmin.ts` | `src/features/platform-admin/types.ts` | Move | Feature folder | Low |
| `src/pages/platform-admin/*` | `src/features/platform-admin/pages/` + same file name | Move | Five pages and two CSS files | Low |
| `src/components/authorization/PermissionGate.tsx` | `src/features/authorization/components/PermissionGate.tsx` | Move | Authorization component. Stays unreachable, as today; removal deferred (D5) | Low |
| `src/assets/*` | Same | Keep unchanged | Unused images and icons. Removal deferred (D5) | None |

## 13. Verified unused files (removal deferred)

Each was checked by searching for imports and references. Under decisions D4 and D5 none of them is removed in this refactoring. They are listed so that a later cleanup can start from verified facts.

| File | Evidence |
|---|---|
| `backend/apps/accounts/views.py` | Shadowed by the `views/` package; stub content |
| `backend/apps/companies/tests.py` | Stub without tests |
| `backend/apps/common/*` | Stubs; referenced only in `INSTALLED_APPS` |
| `HasActiveCompany` in `backend/apps/memberships/permissions/__init__.py` | Every import uses `permissions.company_access` |
| `frontend/src/components/authorization/PermissionGate.tsx` | Not reachable from `main.tsx` |
| `frontend/src/assets/hero.png`, `react.svg`, `vite.svg` | No reference in `src` or `index.html` |
| `backend/apps/__pycache__/__init__.cpython-314.pyc`, `backend/celerybeat-schedule` | Generated at runtime |

`accounts/views.py` stays as a file. After the `views/` package moves to `controllers/`, it becomes an ordinary importable stub with no effect. Removing it is cleanup, deferred under D5.
