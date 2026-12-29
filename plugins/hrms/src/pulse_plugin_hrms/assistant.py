"""HRMS answers for the Pulse assistant. Every tool is read-only and writes nothing."""
from django.db.models import Q
from rest_framework import serializers

from apps.assistant.answers import MAX_ROWS, answer, ask, day, list_card, notice, plural, span, stats_card, target
from apps.assistant.periods import PeriodArgs, period_of
from apps.assistant.privacy import match_names
from apps.assistant.registry import Article, Tool

from .models import CompanyHoliday, Employee, LeaveRequest
from .repositories import attendance_records_for, employees_with_relations, leave_requests_for
from .services.dashboard import dashboard_leave_balances
from .services.scope import decision_employees, read_employees

OWN_LEAVE = ("hrms.leave.view_own", "hrms.leave.view")
OWN_ATTENDANCE = ("hrms.attendance.view_own", "hrms.attendance.view")
TEAM_ATTENDANCE = ("hrms.attendance.view_team", "hrms.attendance.view_all", "hrms.attendance.view")
EMPLOYEE = ("hrms.employee.view_own", "hrms.employee.view_team", "hrms.employee.view_all", "hrms.employee.view")
NO_RECORD = "You don’t have an active employee record in this company."


class NoArgs(serializers.Serializer):
    pass


class LeaveArgs(PeriodArgs):
    status = serializers.ChoiceField(LeaveRequest.Status.values, required=False)


class EmployeeArgs(serializers.Serializer):
    name = serializers.CharField(required=False, max_length=300, help_text=(
        "Name, employee number or placeholder. Null when the person asks about themselves."))


def _scope(ctx, resource, personal=False):
    return read_employees(company=ctx.company, membership=ctx.membership, permissions=ctx.permissions,
                          resource=resource, personal=personal)


def _self(ctx, resource):
    return _scope(ctx, resource, personal=True).filter(employment_status=Employee.EmploymentStatus.ACTIVE).first()


def _name(employee):
    return f"{employee.first_name} {employee.last_name}".strip()


def _days(value):
    return f"{value:f}".rstrip("0").rstrip(".") if "." in f"{value:f}" else f"{value:f}"


def _my_leave_balance(ctx, args):
    employee = _self(ctx, "leave")
    if employee is None:
        return answer(NO_RECORD)
    balances = dashboard_leave_balances(company=ctx.company, employee=employee, today=ctx.today)
    if not balances:
        return answer("No leave types are set up yet.", scope="Your leave")
    rows = [{
        "title": item["leave_type_name"],
        "detail": f"{item['allocated_days']} allocated · {item['used_days']} used · {item['pending_days']} pending",
        "badge": f"{item['available_days']} days available",
    } for item in balances]
    return answer(f"Your leave balance for the leave year {balances[0]['leave_year']}.", scope="Your leave",
                  cards=[list_card(rows[:MAX_ROWS], len(rows), "my-leave")])


def _leave_row(item, title):
    half = f" ({item.get_half_day_period_display().lower()})" if item.is_half_day else ""
    return {"title": title, "detail": f"{span(item.start_date, item.end_date)}{half} · {_days(item.duration)} days",
            "badge": item.get_status_display()}


def _my_leave_requests(ctx, args):
    employee = _self(ctx, "leave")
    if employee is None:
        return answer(NO_RECORD)
    rows = leave_requests_for(company=ctx.company, employees=[employee])
    start, end = period_of(args, ctx.today)
    if args.get("status"):
        rows = rows.filter(status=args["status"])
    if start:
        rows = rows.filter(start_date__lte=end, end_date__gte=start)
    total = rows.count()
    noun = " ".join(filter(None, (args.get("status"), "leave request")))
    when = f" for {span(start, end)}" if start else ""
    return answer(f"{plural(total, noun)}{when}." if total else f"No {noun}s{when}.", scope="Your leave",
                  cards=[list_card([_leave_row(item, item.leave_type.name) for item in rows[:MAX_ROWS]], total, "my-leave")])


def _clock(ctx, value):
    return f"{value.astimezone(ctx.now.tzinfo):%H:%M}" if value else ""


def _attendance_row(ctx, record, title):
    if record.check_out_at:
        minutes = record.worked_duration_seconds // 60
        detail = f"{_clock(ctx, record.check_in_at)} – {_clock(ctx, record.check_out_at)} · {minutes // 60} h {minutes % 60} min"
    else:
        detail = f"Checked in at {_clock(ctx, record.check_in_at)}, not checked out"
    return {"title": title, "detail": detail, "badge": record.get_status_display()}


def _my_attendance(ctx, args):
    employee = _self(ctx, "attendance")
    if employee is None:
        return answer(NO_RECORD)
    start, end = period_of(args, ctx.today, default="this_week")
    records = attendance_records_for(company=ctx.company, employees=[employee])
    current = records.filter(check_out_at__isnull=True).first()
    rows = records.filter(attendance_date__range=(start, end))
    total = rows.count()
    cards = [list_card([_attendance_row(ctx, item, day(item.attendance_date)) for item in rows[:MAX_ROWS]], total, "my-attendance")]
    if current:
        cards.append(notice(f"You are checked in since {_clock(ctx, current.check_in_at)} on {day(current.attendance_date)}."))
    return answer(f"{plural(total, 'attendance record')} for {span(start, end)}." if total
                  else f"No attendance records for {span(start, end)}.", scope="Your attendance", cards=cards)


def _holidays(ctx, args):
    start, end = period_of(args, ctx.today)
    rows = CompanyHoliday.objects.filter(company=ctx.company, date__gte=start or ctx.today).order_by("date", "name")
    if end:
        rows = rows.filter(date__lte=end)
    total = rows.count()
    when = f"for {span(start, end)}" if start else "coming up"
    return answer(f"{plural(total, 'holiday')} {when}." if total else f"No holidays {when}.", scope="Company holidays",
                  cards=[list_card([{"title": item.name, "detail": f"{item.date:%A}, {day(item.date)}"} for item in rows[:MAX_ROWS]],
                                   total, "holidays")])


def _team_attendance(ctx, args):
    company_wide = ctx.has("hrms.attendance.view_all") or (
        ctx.has("hrms.attendance.view") and ctx.has("hrms.attendance.manage"))
    start, end = period_of(args, ctx.today, default="today")
    employees = _scope(ctx, "attendance").exclude(membership=ctx.membership)
    records = attendance_records_for(company=ctx.company, employees=employees).filter(attendance_date__range=(start, end))
    total, open_now = records.count(), records.filter(check_out_at__isnull=True).count()
    one_day = start == end
    rows = [_attendance_row(ctx, item, _name(item.employee) if one_day else f"{_name(item.employee)} · {day(item.attendance_date)}")
            for item in records.order_by("-attendance_date", "employee__first_name", "pk")[:MAX_ROWS]]
    message = (f"{plural(total, 'attendance record')} for {span(start, end)}, {open_now} not checked out."
               if total else f"No attendance records for {span(start, end)}.")
    return answer(message, scope="All other employees" if company_wide else "Your direct reports", cards=[
        list_card(rows, total, "attendance-management"),
        notice("Only people with a record are listed. A missing record does not mean someone was absent."),
    ])


def _leave_approvals(ctx, args):
    employees = decision_employees(company=ctx.company, actor=ctx.user)
    rows = leave_requests_for(company=ctx.company, employees=employees).filter(status=LeaveRequest.Status.PENDING)
    total = rows.count()
    return answer(f"{plural(total, 'leave request')} waiting for a decision." if total else "No leave requests are waiting for a decision.",
                  scope="Requests you can decide",
                  cards=[list_card([_leave_row(item, f"{_name(item.employee)} · {item.leave_type.name}")
                                    for item in rows.order_by("start_date", "pk")[:MAX_ROWS]], total, "leave-approvals")])


def _employee_info(ctx, args):
    if not args.get("name"):
        employee = _scope(ctx, "employee", personal=True).select_related("department", "designation").first()
        return _employee_answer(ctx, employee, "Your employee record") if employee else answer(NO_RECORD)
    rows = employees_with_relations(company=ctx.company).filter(pk__in=_scope(ctx, "employee").values("pk"))
    if args["name"].startswith("id:"):
        rows = rows.filter(pk=args["name"][3:])
    else:
        for word in args["name"].split():
            rows = rows.filter(Q(first_name__icontains=word) | Q(last_name__icontains=word) | Q(employee_number__iexact=word))
    found = list(rows.order_by("first_name", "last_name", "pk")[:MAX_ROWS])
    if not found:
        return answer("I couldn’t find an employee you can access with that name.")
    if len(found) > 1:
        return ask("name", "Which employee do you mean?",
                   [(f"{_name(item)} ({item.employee_number})", f"id:{item.pk}") for item in found])
    return _employee_answer(ctx, found[0], "Employee record")


def _employee_answer(ctx, employee, scope):
    return answer(f"{_name(employee)}.", scope=scope, args={"name": f"id:{employee.pk}"}, cards=[
        stats_card([
            ("Employee number", employee.employee_number),
            ("Department", employee.department.name if employee.department else "Not set"),
            ("Designation", employee.designation.name if employee.designation else "Not set"),
            ("Status", employee.get_employment_status_display()),
        ]),
        list_card([_employee_row(employee)], 1),
    ])


def _employee_row(employee):
    return {"title": _name(employee), "detail": employee.employee_number, "target": target("employee", employee.pk)}


def _open_employee(ctx, pk):
    employee = _scope(ctx, "employee").filter(pk=pk).first()
    return _employee_row(employee) if employee else None


def find_names(company, text):
    """Employee names found in a question, so they can be hidden."""
    return [("PERSON", part) for part in match_names(text, Employee.objects.filter(company=company), "first_name", "last_name")]


RECORDS = {"employee": _open_employee}
PAGES = {
    "my-attendance": "My Attendance", "my-leave": "My Leave", "request-leave": "Request Leave", "holidays": "Holidays",
    "hrms-overview": "HRMS Overview", "employees": "Employees & Organization", "attendance-management": "Attendance Management",
    "leave-management": "Leave & Holidays", "leave-approvals": "Leave Approvals",
}

TOOLS = (
    Tool("hrms.my_leave_balance", "Show the current leave balance of the person asking. It cannot show past or future balances.",
         NoArgs, OWN_LEAVE, _my_leave_balance, prompts=(("What is my leave balance?", {}),)),
    Tool("hrms.my_leave_requests", "List leave requests made by the person asking.", LeaveArgs, OWN_LEAVE, _my_leave_requests,
         prompts=(("Show my leave requests", {}),)),
    Tool("hrms.my_attendance", "List attendance records of the person asking.", PeriodArgs, OWN_ATTENDANCE, _my_attendance,
         prompts=(("Show my attendance this week", {"period": "this_week"}),)),
    Tool("hrms.holidays", "List company holidays. Without a period it lists upcoming holidays.", PeriodArgs, ("hrms.holiday.view",), _holidays,
         prompts=(("What are the upcoming holidays?", {}),)),
    Tool("hrms.team_attendance", "List attendance records of other people the person asking may see. It cannot filter by name and cannot tell who was absent.",
         PeriodArgs, TEAM_ATTENDANCE, _team_attendance, prompts=(("Show my team's attendance today", {"period": "today"}),)),
    Tool("hrms.leave_approvals", "List leave requests waiting for this person's decision.", NoArgs, ("hrms.leave.decide",), _leave_approvals,
         prompts=(("Which leave requests need my approval?", {}),)),
    Tool("hrms.employee_info", "Show the department, designation and status of one employee.", EmployeeArgs, EMPLOYEE, _employee_info),
)

HELP = (
    Article(
        id="apply-leave", title="Apply for leave", page="my-leave",
        keywords=("leave", "apply leave", "request leave", "take leave", "book leave", "time off"),
        all_of=("hrms.leave.request",), any_of=(),
        steps=("Open My Leave. If you don’t see it, open Request Leave.", "Select “Apply for leave”.",
               "Choose the leave type, “Reporting manager” and dates, and enter a reason.", "Select “Submit request”."),
        labels={"features/hrms/pages/LeavePage.tsx": ("Apply for leave",),
                "features/hrms/components/LeaveRequestForm.tsx": ("Reporting manager", "Submit request")},
    ),
    Article(
        id="approve-leave", title="Approve or reject leave", page="leave-approvals",
        keywords=("approve leave", "reject leave", "leave approval", "decide leave", "approve request"),
        all_of=("hrms.leave.decide",), any_of=(),
        steps=("Open Leave Approvals.", "Check the dates and balance of the request.",
               "Select “Approve”, or select “Reject” and enter a reason."),
        labels={"features/hrms/pages/HrLeaveApprovalsPage.tsx": ("Approve", "Reject")},
    ),
    Article(
        id="record-attendance", title="Record your attendance", page="my-attendance",
        keywords=("attendance", "check in", "check out", "clock in", "clock out", "record attendance", "mark attendance"),
        all_of=(), any_of=("hrms.attendance.check_in", "hrms.attendance.check_out"),
        steps=("Open My Attendance.", "Select “Check in” when you start work.", "Select “Check out” when you finish."),
        labels={"features/hrms/pages/AttendancePage.tsx": ("Check in", "Check out")},
    ),
)
