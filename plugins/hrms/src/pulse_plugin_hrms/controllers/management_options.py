from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import Department, Designation, Employee
from .base import HRMSMethodMixin


class ManagementOptionsView(HRMSMethodMixin, APIView):
    """Minimal choices for the employee create and edit forms.

    Gated by hrms.employee.manage alone, so a manage-only user can complete
    employee writes without any read grant. Returns active, company-scoped
    id and name pairs only: no employee detail, status or reporting lines.
    """

    permission_map = {"GET": "hrms.employee.manage"}

    def get(self, request):
        company = request.company
        departments = Department.objects.filter(company=company, is_active=True).order_by("name", "pk")
        designations = Designation.objects.filter(company=company, is_active=True).order_by("name", "pk")
        managers = Employee.objects.filter(
            company=company, employment_status=Employee.EmploymentStatus.ACTIVE,
        ).order_by("first_name", "last_name", "pk")
        return Response({
            "departments": [{"id": item.pk, "name": item.name} for item in departments],
            "designations": [{"id": item.pk, "name": item.name} for item in designations],
            "reporting_managers": [
                {"id": item.pk, "name": f"{item.first_name} {item.last_name}".strip()}
                for item in managers
            ],
        })
