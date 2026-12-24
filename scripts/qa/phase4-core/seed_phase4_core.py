"""Idempotent synthetic seed for the Phase 4 core-authorization QA database.

Run through the QA settings module only (see README.md in this folder). The password comes from
PULSE_QA_PASSWORD and is never written to disk. Creates only @qa.invalid accounts and QA companies.

Expects the registration commands to have run first (seed_core_permissions, sync_plugin_permissions).
Run it with:
  python backend/manage.py shell -c "exec(open('scripts/qa/phase4-core/seed_phase4_core.py').read())"
"""
import os

from django.conf import settings as dj_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.authorization.services.provisioning import provision_company_system_roles
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.plugin_manager.models import ModuleCatalog

# ---- guards: never run against a non-QA or persistent database
db_name = dj_settings.DATABASES["default"]["NAME"]
assert db_name.startswith("pulse_qa_") and db_name == os.environ.get("PULSE_QA_CONFIRM_DATABASE"), \
    "Refusing: confirm the QA database name with PULSE_QA_CONFIRM_DATABASE."
assert os.environ.get("DJANGO_SETTINGS_MODULE") == "qa_settings", "Refusing: run with DJANGO_SETTINGS_MODULE=qa_settings."
PASSWORD = os.environ.get("PULSE_QA_PASSWORD", "")
assert len(PASSWORD) >= 12, "Set PULSE_QA_PASSWORD (12 or more characters) in the session environment."


def company(name, slug):
    obj, _ = Company.objects.get_or_create(name=name, defaults=dict(
        industry="Technology", business_email=f"{slug}@qa.invalid", phone="1234567890",
        address_line_1="1 QA Street", city="QA City", state="QA", postal_code="100001",
        country="India", status=Company.Status.ACTIVE, timezone="Asia/Kolkata"))
    return obj


def module(company_obj, key):
    ModuleCatalog.objects.get_or_create(key=key, defaults=dict(
        name=key.replace("_", " ").title(), description=key, version="1.0",
        status=ModuleCatalog.Status.AVAILABLE, is_registered=True, requires_subscription=False))
    CompanyModule.objects.get_or_create(company=company_obj, module_key=key, defaults=dict(
        status=CompanyModule.Status.INSTALLED, is_enabled=True, installed_by=None))


def user(email, first, last):
    obj = User.objects.filter(email=email).first()
    if obj is None:
        obj = User.objects.create_user(email=email, password=PASSWORD, first_name=first, last_name=last)
    obj.set_password(PASSWORD)
    obj.email_verified_at = obj.email_verified_at or timezone.now()
    obj.save()
    return obj


def membership(u, c, role=CompanyMembership.Role.MEMBER):
    obj, _ = CompanyMembership.objects.get_or_create(user=u, company=c, defaults=dict(
        status=CompanyMembership.Status.ACTIVE, role=role))
    obj.status = CompanyMembership.Status.ACTIVE
    obj.role = role
    obj.save()
    return obj


def role(c, slug, codes, *, name=None, is_system=False, is_protected=False):
    r, _ = CompanyRole.objects.get_or_create(company=c, slug=slug, defaults=dict(
        name=name or slug.replace("-", " ").title(), is_system=is_system, is_protected=is_protected))
    for code in codes:
        RolePermission.objects.get_or_create(role=r, permission=Permission.objects.get(codename=code))
    return r


def grant(m, *roles):
    MembershipRole.objects.filter(membership=m).delete()
    for r in roles:
        MembershipRole.objects.create(membership=m, role=r)


def persona(c, email, first, last, roles=(), role_type=CompanyMembership.Role.MEMBER):
    m = membership(user(email, first, last), c, role_type)
    # Touch role assignments only when roles are given. An empty grant would delete the protected or
    # transition role that the migrations or provisioning already assigned on an earlier run.
    if roles:
        grant(m, *roles)
    return m


# ---- Alpha: billing, company details, role editing, Project Management, legacy admin
alpha = company("QA Phase4 Alpha", "qa-p4-alpha")
module(alpha, "project_management")

owner_m = persona(alpha, "p4-owner@qa.invalid", "Owen", "Owner", role_type=CompanyMembership.Role.OWNER)
provision_company_system_roles(company=alpha)  # owners receive the protected company-admin role

DASH = ["dashboard.view"]
billing_read = role(alpha, "p4-billing-viewer", DASH + ["billing.view"])
billing_manage = role(alpha, "p4-billing-manager", DASH + ["billing.manage"])
billing_both = role(alpha, "p4-billing-full", DASH + ["billing.view", "billing.manage"])
basic = role(alpha, "p4-basic", DASH)
finance_ops = role(alpha, "p4-finance-ops", ["billing.view"], name="Finance Ops")
details_view = role(alpha, "p4-details-viewer", DASH + ["company.settings.view"])
settings_update = role(alpha, "p4-settings-updater", DASH + ["company.settings.update"])
role_manager = role(alpha, "p4-role-manager", DASH + [
    "roles.view", "roles.create", "roles.update", "roles.delete", "roles.permissions.view",
    "roles.permissions.update", "roles.assign", "users.view"])
# Non-protected system roles, so role-editing tests can cover the is_system and not is_protected path.
role(alpha, "legacy-admin", DASH, name="Legacy Admin", is_system=True)
role(alpha, "basic-member", DASH, name="Basic Member", is_system=True)
pm_member = role(alpha, "p4-pm-member", DASH + [
    "project_management.overview.view", "project_management.projects.view_own",
    "project_management.tasks.view_own", "project_management.tasks.update_own_status"])

persona(alpha, "p4-billing-read@qa.invalid", "Rhea", "Read", [billing_read])
persona(alpha, "p4-billing-manage@qa.invalid", "Mark", "Manage", [billing_manage])
persona(alpha, "p4-billing-both@qa.invalid", "Bella", "Both", [billing_both])
persona(alpha, "p4-no-billing@qa.invalid", "Nina", "None", [basic])
persona(alpha, "p4-custom-billing@qa.invalid", "Cara", "Custom", [finance_ops])
persona(alpha, "p4-custom-billing-2@qa.invalid", "Cole", "Custom", [finance_ops])
persona(alpha, "p4-details-view@qa.invalid", "Dina", "Details", [details_view])
persona(alpha, "p4-settings-update@qa.invalid", "Sue", "Settings", [settings_update])
persona(alpha, "p4-role-manager@qa.invalid", "Rolf", "Roles", [role_manager])
persona(alpha, "p4-pm-member@qa.invalid", "Pia", "Member", [pm_member])

# Delegation scenarios: actors may grant only what they effectively hold (plus the management right).
# p4-delegator holds billing.view but NOT billing.manage, so it may grant billing.view but never billing.manage.
delegator_role = role(alpha, "p4-delegator-role", DASH + [
    "roles.view", "roles.create", "roles.update", "roles.permissions.view", "roles.permissions.update",
    "roles.assign", "users.view", "billing.view"])
# p4-inviter may invite, but holds no billing.manage: invitations to billing.manage roles must be refused.
inviter_role = role(alpha, "p4-inviter-role", DASH + [
    "users.view", "users.invite", "roles.view", "billing.view"])
persona(alpha, "p4-delegator@qa.invalid", "Dale", "Delegator", [delegator_role])
persona(alpha, "p4-inviter@qa.invalid", "Ivy", "Inviter", [inviter_role])
# Legacy ADMIN: no role-name bypass after deployment. The transition migration gives billing to this
# membership only if it existed when the migration ran (see the staged QA flow in README.md).
persona(alpha, "p4-legacy-admin@qa.invalid", "Lou", "Legacy", role_type=CompanyMembership.Role.ADMIN)

# ---- Beta: cross-company denial and its own owner and legacy admin
beta = company("QA Phase4 Beta", "qa-p4-beta")
module(beta, "project_management")
persona(beta, "p4-beta-owner@qa.invalid", "Ben", "Owner", role_type=CompanyMembership.Role.OWNER)
provision_company_system_roles(company=beta)
beta_basic = role(beta, "p4-beta-basic", DASH)
beta_billing = role(beta, "p4-beta-billing", DASH + ["billing.view", "billing.manage"])
# Same person as a billing reader in Alpha, but only dashboard access in Beta.
read_beta = membership(user("p4-billing-read@qa.invalid", "Rhea", "Read"), beta)
grant(read_beta, beta_basic)
persona(beta, "p4-beta-billing@qa.invalid", "Bo", "Billing", [beta_billing])
persona(beta, "p4-beta-legacy-admin@qa.invalid", "Ada", "Legacy", role_type=CompanyMembership.Role.ADMIN)

print("SEEDED phase4", {
    "database": db_name,
    "companies": Company.objects.filter(name__startswith="QA Phase4").count(),
    "qa_users": User.objects.filter(email__endswith="@qa.invalid", email__startswith="p4-").count(),
    "permissions": Permission.objects.count(),
})
