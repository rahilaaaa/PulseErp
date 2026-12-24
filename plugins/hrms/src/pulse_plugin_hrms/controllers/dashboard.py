from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authorization.access import get_company_permissions
from apps.company_modules.permissions import HasInstalledModule
from apps.memberships.permissions.company_access import HasActiveCompany

from ..models import AttendanceRecord, CompanyHoliday, Employee, LeaveRequest
from ..serializers.attendance import AttendanceSerializer
from ..serializers.leave import LeaveRequestSerializer
from ..services.attendance import attendance_date_for
from ..services.dashboard import dashboard_leave_balances, dashboard_team_sections
from ..services.scope import can_read


class HRMSHomeView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        HasInstalledModule,
    ]

    module_key = "hrms"

    def get(self, request):
        return Response({
            "module": "HRMS",
            "status": "available",
            "company": {
                "id": request.company.id,
                "name": request.company.name,
            },
        })


class HRMSDashboardView(APIView):
    """Return only dashboard sections authorized for the active company."""

    permission_classes = [IsAuthenticated, HasActiveCompany, HasInstalledModule]
    module_key = "hrms"

    def get(self, request):
        company = request.company
        membership = request.company_membership
        now = timezone.now()
        today = attendance_date_for(company, now)
        permissions = get_company_permissions(user=request.user, company=company)
        employee = Employee.objects.filter(company=company, membership=membership,
            employment_status=Employee.EmploymentStatus.ACTIVE).select_related("department", "designation").first()
        widgets = {}
        if employee is not None and can_read(resource="employee", permissions=permissions, personal=True):
            widgets["profile"] = {
                "id": employee.id, "employee_number": employee.employee_number,
                "name": f"{employee.first_name} {employee.last_name}".strip(),
                "department": employee.department.name if employee.department else None,
                "designation": employee.designation.name if employee.designation else None,
                "joining_date": employee.joining_date, "employment_status": employee.employment_status,
            }
        can_view_attendance = can_read(resource="attendance", permissions=permissions, personal=True)
        can_check_in = "hrms.attendance.check_in" in permissions
        can_check_out = "hrms.attendance.check_out" in permissions
        if employee is not None and (can_view_attendance or can_check_in or can_check_out):
            records = AttendanceRecord.objects.filter(company=company, employee=employee).select_related("employee")
            current = records.filter(check_out_at__isnull=True).first()
            today_records = list(records.filter(attendance_date=today)) if can_view_attendance else []
            latest = today_records[0] if today_records else None
            widgets["attendance"] = {
                "date": today,
                "record": AttendanceSerializer(current or latest).data if can_view_attendance and (current or latest) else None,
                "worked_duration_seconds": sum(r.worked_duration_seconds or 0 for r in today_records),
                "can_check_in": current is None and can_check_in,
                "can_check_out": current is not None and can_check_out,
                "can_view": can_view_attendance,
            }
        if employee is not None and can_read(resource="leave", permissions=permissions, personal=True):
            requests = LeaveRequest.objects.filter(company=company, employee=employee).select_related("employee", "leave_type").prefetch_related("history")[:5]
            widgets["leave"] = {"balances": dashboard_leave_balances(company=company, employee=employee, today=today),
                "recent_requests": LeaveRequestSerializer(requests, many=True).data,
                "can_request": "hrms.leave.request" in permissions}
        if "hrms.holiday.view" in permissions:
            widgets["holidays"] = list(CompanyHoliday.objects.filter(company=company, date__gte=today).order_by("date", "name").values("id", "date", "name")[:5])

        widgets.update(dashboard_team_sections(
            company=company, membership=membership, permissions=permissions, today=today,
        ))
        return Response({"company_id": company.pk, "date": today, "timezone": company.timezone,
            "has_active_employee": employee is not None, "widgets": widgets})
