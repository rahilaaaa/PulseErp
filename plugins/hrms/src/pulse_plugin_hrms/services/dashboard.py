import calendar
from datetime import date
from decimal import Decimal

from django.db.models import Sum

from ..models import AttendanceRecord, Employee, LeaveBalance, LeavePolicy, LeaveRequest, LeaveType
from .scope import can_read, read_employees, decision_employees


def dashboard_leave_balances(*, company, employee, today):
    """Project current balances without creating policies or balance rows."""
    policy = LeavePolicy.objects.filter(company=company).first() or LeavePolicy(company=company)
    # Clamp Feb 29 to Feb 28 in non-leap years, including legacy policies.
    start = date(today.year, policy.leave_year_start_month, min(policy.leave_year_start_day, calendar.monthrange(today.year, policy.leave_year_start_month)[1]))
    year = today.year if today >= start else today.year - 1
    existing = {b.leave_type_id: b for b in LeaveBalance.objects.filter(company=company, employee=employee, leave_year=year)}
    start = date(year, policy.leave_year_start_month, min(policy.leave_year_start_day, calendar.monthrange(year, policy.leave_year_start_month)[1]))
    end = date(year + 1, policy.leave_year_start_month, min(policy.leave_year_start_day, calendar.monthrange(year + 1, policy.leave_year_start_month)[1]))
    totals = {(r["leave_type_id"], r["status"]): r["days"] for r in LeaveRequest.objects.filter(company=company, employee=employee, start_date__gte=start, start_date__lt=end).values("leave_type_id", "status").annotate(days=Sum("duration"))}
    result = []
    for kind in LeaveType.objects.filter(company=company, is_active=True):
        balance = existing.get(kind.pk)
        # As in sync_leave_balance: an unused balance follows HR's current allocation.
        used = balance and (balance.used_days or balance.pending_days)
        allocated = balance.allocated_days if used else kind.annual_allocation
        approved = totals.get((kind.pk, LeaveRequest.Status.APPROVED), Decimal("0"))
        pending = totals.get((kind.pk, LeaveRequest.Status.PENDING), Decimal("0"))
        result.append({"id": balance.pk if balance else None, "leave_type": kind.pk, "leave_type_name": kind.name, "leave_year": year, "allocated_days": str(allocated), "used_days": str(approved), "pending_days": str(pending), "available_days": str(allocated - approved - pending)})
    return result


def dashboard_team_sections(*, company, membership, permissions, today):
    # Company scope is selected per capability; a user may receive both sections.
    direct_reports = Employee.objects.filter(company=company, reporting_manager__company=company,
        reporting_manager__membership=membership)
    has_reports = direct_reports.exists()
    active = Employee.objects.filter(company=company, employment_status=Employee.EmploymentStatus.ACTIVE, joining_date__lte=today)

    sections = {}

    def section(broad):
        return sections.setdefault("hr" if broad else "team", {})

    if can_read(resource="employee", permissions=permissions):
        broad = "hrms.employee.view_all" in permissions or ("hrms.employee.view" in permissions and "hrms.employee.manage" in permissions)
        if broad or (has_reports and ({"hrms.employee.view_team", "hrms.employee.view"} & permissions)):
            employees = read_employees(company=company, membership=membership, permissions=permissions, resource="employee")
            if not broad:
                employees = employees.exclude(membership=membership)
            section(broad)["total_active_employees"] = active.filter(pk__in=employees).count()
    if can_read(resource="attendance", permissions=permissions):
        broad = "hrms.attendance.view_all" in permissions or ("hrms.attendance.view" in permissions and "hrms.attendance.manage" in permissions)
        if broad or (has_reports and ({"hrms.attendance.view_team", "hrms.attendance.view"} & permissions)):
            employees = active.filter(pk__in=read_employees(company=company, membership=membership, permissions=permissions, resource="attendance"))
            if not broad:
                employees = employees.exclude(membership=membership)
            records = AttendanceRecord.objects.filter(company=company, employee__in=employees, attendance_date=today)
            section(broad).update({
                "present_employees": records.values("employee_id").distinct().count(),
                "incomplete_attendance": records.filter(check_out_at__isnull=True).values("employee_id").distinct().count(),
            })
    if can_read(resource="leave", permissions=permissions):
        broad = "hrms.leave.view_all" in permissions or ("hrms.leave.view" in permissions and "hrms.employee.manage" in permissions)
        if broad or (has_reports and ({"hrms.leave.view_team", "hrms.leave.view"} & permissions)):
            employees = read_employees(company=company, membership=membership, permissions=permissions, resource="leave")
            if not broad:
                employees = employees.exclude(membership=membership)
            requests = LeaveRequest.objects.filter(company=company, employee__in=employees)
            section(broad)["pending_leave_requests"] = requests.filter(status=LeaveRequest.Status.PENDING).count()
            if "hrms.leave.decide" in permissions:
                section(broad)["pending_leave_approvals"] = LeaveRequest.objects.filter(company=company,
                    employee__in=decision_employees(company=company, actor=membership.user), status=LeaveRequest.Status.PENDING).count()
    return sections
