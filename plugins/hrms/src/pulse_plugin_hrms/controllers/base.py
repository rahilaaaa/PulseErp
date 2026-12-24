from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated

from apps.authorization.access import get_company_permissions

from ..permissions import HasHRMSPermission
from ..services.scope import read_employees


class HRMSMethodMixin:
    module_key = "hrms"
    permission_classes = [IsAuthenticated, HasHRMSPermission]


class CompanyScopedCrudMixin(HRMSMethodMixin):
    model = None
    serializer_class = None
    view_permission = None
    manage_permission = None

    def get_queryset(self):
        return self.model.objects.filter(company=self.request.company)

    def get_serializer_context(self):
        return {"company": self.request.company, "actor": self.request.user}

    def perform_create(self, serializer):
        serializer.save(company=self.request.company)


class AttendancePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


def _parse_date_filter(value, field_name):
    if not value:
        return None
    from rest_framework.fields import DateField
    try:
        return DateField().to_internal_value(value)
    except Exception as exc:
        raise DRFValidationError({field_name: "Use an ISO date (YYYY-MM-DD)."}) from exc


def _employee_scope(request, *, resource="employee", personal=False):
    return read_employees(company=request.company, membership=request.company_membership,
        permissions=get_company_permissions(user=request.user, company=request.company),
        resource=resource, personal=personal)
