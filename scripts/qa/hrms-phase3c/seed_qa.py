"""Idempotent synthetic seed for the Phase 3C QA database.

Run through the QA settings module only:
  PULSE_QA_DATABASE_NAME=pulse_qa_hrms_phase3c PULSE_QA_CONFIRM_DATABASE=pulse_qa_hrms_phase3c \
  PULSE_QA_PASSWORD=<12+ chars> DJANGO_SETTINGS_MODULE=qa_settings \
  python backend/manage.py shell -c "exec(open('scripts/qa/hrms-phase3c/seed_qa.py').read())"

Creates only @qa.invalid accounts and QA companies. Passwords come from PULSE_QA_PASSWORD.
"""
import os
from datetime import date, timedelta

from django.conf import settings as dj_settings
from django.db.models import F
from django.utils import timezone

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_hrms.models import AttendanceRecord, CompanyHoliday, Department, Designation, Employee, LeaveRequest, LeaveType

# ---- guards: this script must never run against a non-QA or persistent database
db_name = dj_settings.DATABASES["default"]["NAME"]
assert db_name.startswith("pulse_qa_") and db_name == os.environ.get("PULSE_QA_CONFIRM_DATABASE"), "Refusing: confirm the QA database name."
assert os.environ.get("DJANGO_SETTINGS_MODULE") == "qa_settings", "Refusing: run with DJANGO_SETTINGS_MODULE=qa_settings."
PASSWORD = os.environ.get("PULSE_QA_PASSWORD", "")
assert len(PASSWORD) >= 12, "Set PULSE_QA_PASSWORD (12 or more characters)."
TODAY = timezone.localdate()


def company(name, slug):
    obj, _ = Company.objects.get_or_create(name=name, defaults=dict(
        industry="Technology", business_email=f"{slug}@qa.invalid", phone="1234567890",
        address_line_1="1 QA Street", city="QA City", state="QA", postal_code="100001",
        country="India", status=Company.Status.ACTIVE, timezone="Asia/Kolkata"))
    return obj


def module(company_obj, key):
    ModuleCatalog.objects.get_or_create(key=key, defaults=dict(name=key.replace("_", " ").title(), description=key,
        version="1.0", status=ModuleCatalog.Status.AVAILABLE, is_registered=True, requires_subscription=False))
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
    obj, _ = CompanyMembership.objects.get_or_create(user=u, company=c, defaults=dict(status=CompanyMembership.Status.ACTIVE, role=role))
    obj.status = CompanyMembership.Status.ACTIVE
    obj.role = role
    obj.save()
    return obj


def role(c, slug, codes):
    r, _ = CompanyRole.objects.get_or_create(company=c, slug=slug, defaults=dict(name=slug.replace("-", " ").title()))
    for code in codes:
        RolePermission.objects.get_or_create(role=r, permission=Permission.objects.get(codename=code))
    return r


def grant(m, *roles):
    MembershipRole.objects.filter(membership=m).delete()
    for r in roles:
        MembershipRole.objects.create(membership=m, role=r)


def emp(c, m, number, first, last, manager=None, status=Employee.EmploymentStatus.ACTIVE, dept=None, desig=None):
    obj, _ = Employee.objects.get_or_create(company=c, employee_number=number, defaults=dict(
        membership=m, first_name=first, last_name=last, joining_date=date(2025, 1, 1),
        employment_status=status, reporting_manager=manager, department=dept, designation=desig))
    obj.membership = m
    obj.reporting_manager = manager
    obj.employment_status = status
    obj.department = dept
    obj.designation = desig
    obj.save()
    return obj


# ---- QA Acme (HRMS and Project Management)
acme = company("QA Acme", "qa-acme")
module(acme, "hrms")
module(acme, "project_management")
eng, _ = Department.objects.get_or_create(company=acme, name="Engineering", defaults=dict(is_active=True))
ops, _ = Department.objects.get_or_create(company=acme, name="Operations", defaults=dict(is_active=True))
dev, _ = Designation.objects.get_or_create(company=acme, name="Engineer", defaults=dict(is_active=True))
lt, _ = LeaveType.objects.get_or_create(company=acme, name="Casual Leave", defaults=dict(annual_allocation="10.00", is_active=True))

ROLE_CODES = {
    "qa-own-employee": ["hrms.employee.view_own", "hrms.attendance.view_own", "hrms.leave.view_own"],
    "qa-own-attendance": ["hrms.attendance.view_own"],
    "qa-own-leave": ["hrms.leave.view_own"],
    "qa-team-reader": ["hrms.employee.view_team", "hrms.attendance.view_team", "hrms.leave.view_team"],
    "qa-company-reader": ["hrms.employee.view_all", "hrms.attendance.view_all", "hrms.leave.view_all"],
    "qa-own-plus-team": ["hrms.leave.view_own", "hrms.leave.view_team", "hrms.employee.view_own", "hrms.employee.view_team"],
    "qa-attend-own-part": ["hrms.attendance.view_own"],
    "qa-attend-team-part": ["hrms.attendance.view_team"],
    "qa-request-only": ["hrms.leave.request"],
    "qa-decision-only": ["hrms.leave.decide"],
    "qa-action-attendance": ["hrms.attendance.check_in", "hrms.attendance.check_out"],
    "qa-hr-manager": ["hrms.employee.view_all", "hrms.employee.manage", "hrms.attendance.view_all", "hrms.attendance.manage",
        "hrms.leave.view_all", "hrms.leave.manage", "hrms.leave.decide", "hrms.department.view", "hrms.department.manage",
        "hrms.designation.view", "hrms.designation.manage", "hrms.holiday.view", "hrms.holiday.manage"],
    "qa-manage-only": ["hrms.employee.manage"],
    "qa-legacy-only": ["hrms.employee.view", "hrms.attendance.view", "hrms.leave.view"],
    "qa-mixed": ["hrms.employee.view", "hrms.leave.view_all", "hrms.attendance.view_own"],
    "qa-no-mapping": ["hrms.leave.view_own"],
    "qa-inactive-map": ["hrms.attendance.view_own"],
    "qa-revocable": ["hrms.leave.view_own"],
}
ROLES = {slug: role(acme, slug, codes) for slug, codes in ROLE_CODES.items()}

tara_m = membership(user("qa-team-lead@qa.invalid", "Tara", "Lead"), acme)
grant(tara_m, ROLES["qa-team-reader"])
tara = emp(acme, tara_m, "QA-001", "Tara", "Lead", dept=eng, desig=dev)


def person(slug, first, last, number, manager, roles, dept=eng, status=Employee.EmploymentStatus.ACTIVE, mapped=True):
    u = user(f"{slug}@qa.invalid", first, last)
    m = membership(u, acme)
    grant(m, *roles)
    e = emp(acme, m, number, first, last, manager=manager, status=status, dept=dept, desig=dev) if mapped else None
    return u, m, e


_, _, olu = person("qa-own-employee", "Olu", "Employee", "QA-002", tara, [ROLES["qa-own-employee"]])
ina = emp(acme, None, "QA-003", "Ina", "Former", manager=tara, status=Employee.EmploymentStatus.INACTIVE, dept=eng, desig=dev)
_, dana_m, dana = person("qa-decision-only", "Dana", "Decider", "QA-004", None, [ROLES["qa-decision-only"]], dept=ops)
_, _, ava = person("qa-own-attendance", "Ava", "Attend", "QA-005", tara, [ROLES["qa-own-attendance"]])
_, _, leo = person("qa-own-leave", "Leo", "Leave", "QA-006", None, [ROLES["qa-own-leave"]])
_, _, rita = person("qa-request-only", "Rita", "Requester", "QA-007", dana, [ROLES["qa-request-only"]], dept=ops)
_, _, ace = person("qa-action-attendance", "Ace", "Action", "QA-008", dana, [ROLES["qa-action-attendance"]], dept=ops)
_, _, hana = person("qa-hr-manager", "Hana", "HR", "QA-009", None, [ROLES["qa-hr-manager"]])
_, _, lena = person("qa-legacy-only", "Lena", "Legacy", "QA-010", hana, [ROLES["qa-legacy-only"]])
_, _, mo = person("qa-mixed", "Mo", "Mixed", "QA-011", hana, [ROLES["qa-mixed"]])
_, _, cam = person("qa-own-plus-team", "Cam", "Combined", "QA-012", None, [ROLES["qa-own-plus-team"]])
for e in (ava, leo):
    e.reporting_manager = cam
    e.save(update_fields=["reporting_manager"])
for e in (rita, ace):
    e.reporting_manager = dana
    e.save(update_fields=["reporting_manager"])
_, _, mia = person("qa-multi-role", "Mia", "Multi", "QA-013", tara, [ROLES["qa-attend-own-part"], ROLES["qa-attend-team-part"]])
owen_m = membership(user("qa-legacy-owner@qa.invalid", "Owen", "Owner"), acme, CompanyMembership.Role.OWNER)
grant(owen_m)
emp(acme, owen_m, "QA-014", "Owen", "Owner", dept=eng, desig=dev)
person("qa-missing-mapping", "Mark", "Missing", "QA-UNUSED-1", None, [ROLES["qa-no-mapping"]], mapped=False)
person("qa-inactive-mapping", "Ivy", "Inactive", "QA-015", None, [ROLES["qa-inactive-map"]], status=Employee.EmploymentStatus.INACTIVE)
person("qa-revocable", "Rory", "Revoke", "QA-016", None, [ROLES["qa-revocable"]])
cr_m = membership(user("qa-company-reader@qa.invalid", "Cora", "Reader"), acme)
grant(cr_m, ROLES["qa-company-reader"])
# Manage-only: can create employees with options, has no read grant and no employee record.
mm_m = membership(user("qa-manage-only@qa.invalid", "Max", "Manage"), acme)
grant(mm_m, ROLES["qa-manage-only"])

# ---- QA Beta (HRMS only): company-switch account and a company-wide reader
beta = company("QA Beta", "qa-beta")
module(beta, "hrms")
beta_dept, _ = Department.objects.get_or_create(company=beta, name="Beta Ops", defaults=dict(is_active=True))
sam_u = user("qa-switch-user@qa.invalid", "Sam", "Switch")
sam_a = membership(sam_u, acme)
grant(sam_a, ROLES["qa-own-leave"])
emp(acme, sam_a, "QA-017", "Sam", "Switch", dept=ops)
sam_b = membership(sam_u, beta)
beta_role = role(beta, "qa-beta-company-reader", ["hrms.employee.view_all", "hrms.leave.view_own"])
grant(sam_b, beta_role)
emp(beta, sam_b, "BETA-001", "Sam", "Switch", dept=beta_dept)
bea_m = membership(user("qa-beta-colleague@qa.invalid", "Bea", "Colleague"), beta)
grant(bea_m, beta_role)
emp(beta, bea_m, "BETA-002", "Bea", "Colleague", dept=beta_dept)

# ---- sample operational data in Acme (today and pending requests for decision tests)
now = timezone.now()
# A previous seed day may have left Ace's sample check-in open. Close only
# that synthetic record before creating today's open sample; otherwise the
# one-open-attendance-per-employee constraint rejects a later seed run.
AttendanceRecord.objects.filter(
    company=acme, employee=ace, check_out_at__isnull=True,
).exclude(attendance_date=TODAY).update(
    check_out_at=F("check_in_at") + timedelta(hours=1),
    status=AttendanceRecord.Status.PRESENT,
)
for e in (olu, ava, ace, mia):
    AttendanceRecord.objects.get_or_create(company=acme, employee=e, attendance_date=TODAY, defaults=dict(
        check_in_at=now - timedelta(hours=3), check_out_at=None if e is ace else now - timedelta(hours=1)))
for e, start in ((olu, TODAY + timedelta(days=20)), (rita, TODAY + timedelta(days=25)), (ava, TODAY + timedelta(days=30))):
    LeaveRequest.objects.get_or_create(company=acme, employee=e, start_date=start, defaults=dict(
        leave_type=lt, end_date=start, duration="1.00", reason="QA sample reason", status=LeaveRequest.Status.PENDING))
CompanyHoliday.objects.get_or_create(company=acme, date=TODAY + timedelta(days=40), defaults=dict(name="QA Holiday"))

print("SEEDED", {"database": db_name, "companies": Company.objects.filter(name__startswith="QA ").count(),
    "qa_users": User.objects.filter(email__endswith="@qa.invalid").count(),
    "employees": Employee.objects.filter(company__name__startswith="QA ").count()})
