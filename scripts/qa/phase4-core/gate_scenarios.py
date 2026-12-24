"""Deployment-gate scenarios on a disposable database (never the persistent one).

Run through the QA settings module only, with PULSE_QA_DATABASE_NAME=pulse_qa_phase4_gate:
  python backend/manage.py shell -c "exec(open('scripts/qa/phase4-core/gate_scenarios.py').read())"

Each scenario breaks one prerequisite, checks that the gate refuses, then restores it with the
same functions the migrations use. Output lists the result of every scenario.
"""
import io
import os
from importlib import import_module

from django.apps import apps as registry
from django.conf import settings as dj_settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.authorization.services.provisioning import provision_company_system_roles
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole

db_name = dj_settings.DATABASES["default"]["NAME"]
assert db_name.startswith("pulse_qa_") and db_name == os.environ.get("PULSE_QA_CONFIRM_DATABASE"), "Refusing: confirm QA database."
assert db_name != "pulse_qa_phase4_core", "Refusing: use the separate gate database, not the QA seed database."
assert os.environ.get("DJANGO_SETTINGS_MODULE") == "qa_settings", "Refusing: run with DJANGO_SETTINGS_MODULE=qa_settings."

REG = import_module("apps.authorization.migrations.0006_billing_permissions")
LEG = import_module("apps.authorization.migrations.0007_legacy_admin_billing_transition")
LEGACY_0005 = "0005_remove_leave_decide_from_department_manager"
BILLING = ("billing.view", "billing.manage")
RESULTS = []


def record(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(("PASS " if ok else "FAIL ") + name + (f" :: {detail}" if detail else ""))


def run_verify():
    out = io.StringIO()
    try:
        call_command("verify_billing_authorization", stdout=out, stderr=io.StringIO())
        return True, out.getvalue()
    except CommandError as exc:
        return False, out.getvalue() + str(exc)


def applied_0007():
    executor = MigrationExecutor(connection)
    return ("authorization", "0007_legacy_admin_billing_transition") in executor.loader.applied_migrations


# ---- start from the head schema, then reproduce the pre-deployment database
call_command("migrate", verbosity=0)
call_command("migrate", "authorization", LEGACY_0005, verbosity=0)
call_command("seed_core_permissions", verbosity=0)
call_command("sync_plugin_permissions", verbosity=0)

unprovisioned = Company.objects.create(name="Gate Unprovisioned", business_email="unprovisioned@qa.invalid", status=Company.Status.ACTIVE)
admin_user = User.objects.create_user(email="admin@gate.qa.invalid", password=None)
admin = CompanyMembership.objects.create(user=admin_user, company=unprovisioned, role=CompanyMembership.Role.ADMIN, status=CompanyMembership.Status.ACTIVE)

# ---- G1: migration gate refuses an unprovisioned company
try:
    call_command("migrate", verbosity=0)
    record("G1 migration refuses unprovisioned company", False, "migrate succeeded")
except Exception as exc:  # noqa: BLE001 - the gate's exception type is RuntimeError, wrapped by migrate
    record("G1 migration refuses unprovisioned company", not applied_0007(), f"{type(exc).__name__}: {str(exc)[:120]}")

# ---- G2: recovery after provisioning
provision_company_system_roles(company=unprovisioned)
call_command("migrate", verbosity=0)
record("G2 migration completes after provisioning", applied_0007())
ok, _ = run_verify()
record("G2 verify passes on the correctly configured database", ok)

# ---- V1: missing grant on protected Company Admin
RolePermission.objects.filter(role__company=unprovisioned, role__slug="company-admin", permission__codename="billing.manage").delete()
ok, out = run_verify()
record("V1 verify detects missing protected grant", not ok and "lack a billing grant" in out)
REG.grant_company_admin(registry)

# ---- V2: incomplete legacy transition
MembershipRole.objects.filter(membership=admin).delete()
ok, out = run_verify()
record("V2 verify detects incomplete legacy transition", not ok and "legacy billing role" in out)
# Restore the assignment only. Re-running the forward step would now refuse, because the role exists.
legacy_role = CompanyRole.objects.get(company=unprovisioned, slug=LEG.LEGACY_ADMIN_ROLE_SLUG)
MembershipRole.objects.get_or_create(membership=admin, role=legacy_role)

# ---- V3: missing permission row (grants removed first because of PROTECT)
RolePermission.objects.filter(permission__codename="billing.view").delete()
Permission.objects.filter(codename="billing.view").delete()
ok, out = run_verify()
record("V3 verify detects missing permission row", not ok and "missing permission row: billing.view" in out)
REG.register_billing_permissions(registry)
REG.grant_company_admin(registry)

# ---- V4: permission row present but not active core
Permission.objects.filter(codename="billing.manage").update(is_active=False)
ok, out = run_verify()
record("V4 verify detects inactive billing row", not ok and "not active core" in out)
Permission.objects.filter(codename="billing.manage").update(is_active=True)

ok, _ = run_verify()
record("RESTORED verify passes again", ok)

failed = [name for name, ok, _ in RESULTS if not ok]
print("SUMMARY", {"scenarios": len(RESULTS), "failed": len(failed), "database": db_name})
