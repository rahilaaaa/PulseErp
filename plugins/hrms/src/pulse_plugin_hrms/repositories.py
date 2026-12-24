from .models import AttendanceRecord, Employee, LeaveBalance, LeaveRequest


def employees_with_relations(*, company):
    return Employee.objects.filter(company=company).select_related(
        "membership__user", "department", "designation", "reporting_manager",
    )


def attendance_records_for(*, company, employees):
    return AttendanceRecord.objects.filter(company=company).select_related(
        "employee", "employee__department",
    ).filter(employee__in=employees)


def leave_balances_for(*, company, employees):
    return LeaveBalance.objects.filter(company=company, employee__in=employees).select_related(
        "employee", "leave_type",
    )


def leave_requests_for(*, company, employees):
    return LeaveRequest.objects.filter(company=company).select_related(
        "employee", "employee__department", "leave_type", "decided_by",
    ).prefetch_related("history").filter(employee__in=employees)


def load_leave_request(leave_request_id):
    return (
        LeaveRequest.objects
        .select_related(
            "company", "leave_type",
            "employee__membership__user",
            "reporting_manager__membership__user",
        )
        .filter(pk=leave_request_id)
        .first()
    )
