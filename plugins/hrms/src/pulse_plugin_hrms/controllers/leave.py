from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.generics import ListAPIView, ListCreateAPIView, RetrieveUpdateAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authorization.access import has_company_permission
from apps.memberships.models import CompanyMembership

from ..models import Employee, LeaveBalance, LeavePolicy, LeaveRequest, LeaveType
from ..repositories import leave_balances_for, leave_requests_for
from ..serializers.leave import (
    LeaveBalanceSerializer, LeaveDecisionSerializer, LeavePolicySerializer,
    LeaveRequestCreateSerializer, LeaveRequestSerializer, LeaveTypeSerializer,
)
from ..services.attendance import attendance_date_for
from ..services.leave import (
    cancel_leave_request, decide_leave_request, ensure_leave_balances, leave_year_for, submit_leave_request,
)
from ..services.dashboard import dashboard_leave_balances
from ..services.scope import decision_employees, read_permissions
from .base import AttendancePagination, CompanyScopedCrudMixin, HRMSMethodMixin, _employee_scope, _parse_date_filter


class LeaveTypeListView(CompanyScopedCrudMixin, ListCreateAPIView):
    model = LeaveType
    serializer_class = LeaveTypeSerializer
    permission_map = {"GET": "hrms.leave.view", "POST": "hrms.leave.manage"}
    permission_any_map = {"GET": read_permissions("leave")}

    def get_queryset(self):
        qs = super().get_queryset()
        if not has_company_permission(user=self.request.user, company=self.request.company, permission="hrms.leave.manage"):
            qs = qs.filter(is_active=True)
        return qs


class LeaveTypeDetailView(CompanyScopedCrudMixin, RetrieveUpdateAPIView):
    model = LeaveType
    serializer_class = LeaveTypeSerializer
    permission_map = {"GET": "hrms.leave.view", "PATCH": "hrms.leave.manage"}
    permission_any_map = {"GET": read_permissions("leave")}


class LeavePolicyView(HRMSMethodMixin, RetrieveUpdateAPIView):
    permission_map = {"GET": "hrms.leave.view", "PATCH": "hrms.leave.manage"}
    permission_any_map = {"GET": read_permissions("leave")}
    serializer_class = LeavePolicySerializer

    def get_object(self):
        policy, _created = LeavePolicy.objects.get_or_create(company=self.request.company)
        return policy

    def get_serializer_context(self):
        return {"company": self.request.company, "actor": self.request.user}


def _current_leave_year(company):
    return leave_year_for(company=company, target_date=attendance_date_for(company, timezone.now()))


class LeaveRequestOptionsView(HRMSMethodMixin, APIView):
    permission_map = {"GET": "hrms.leave.request"}

    def get(self, request):
        employee = get_object_or_404(Employee, company=request.company,
            membership=request.company_membership, employment_status=Employee.EmploymentStatus.ACTIVE)
        today = attendance_date_for(request.company, timezone.now())
        policy = LeavePolicy.objects.filter(company=request.company).first() or LeavePolicy(company=request.company)
        return Response({
            "leave_types": list(LeaveType.objects.filter(company=request.company, is_active=True)
                .order_by("name").values("id", "name")),
            "eligibility": {"can_request": True, "allow_half_day": policy.allow_half_day,
                "allow_past_requests": policy.allow_past_requests},
            "balances": [{"leave_type": item["leave_type"], "available_days": item["available_days"]}
                for item in dashboard_leave_balances(company=request.company, employee=employee, today=today)],
        })


def _decision_projection(item):
    balances = dashboard_leave_balances(company=item.company, employee=item.employee,
        today=item.start_date)
    available = next((row["available_days"] for row in balances
        if row["leave_type"] == item.leave_type_id), None)
    return {
        "id": item.pk, "employee": item.employee_id,
        "employee_name": f"{item.employee.first_name} {item.employee.last_name}".strip(),
        "leave_type": item.leave_type_id, "leave_type_name": item.leave_type.name,
        "start_date": item.start_date, "end_date": item.end_date,
        "duration": item.duration, "is_half_day": item.is_half_day,
        "reason": item.reason, "status": item.status, "submitted_at": item.submitted_at,
        "available_days": available,
    }


class LeaveApprovalListView(HRMSMethodMixin, ListAPIView):
    permission_map = {"GET": "hrms.leave.decide"}
    pagination_class = AttendancePagination

    def get_queryset(self):
        qs = leave_requests_for(company=self.request.company,
            employees=decision_employees(company=self.request.company, actor=self.request.user))
        status_filter = self.request.query_params.get("status")
        return qs.filter(status=status_filter) if status_filter else qs

    def list(self, request, *args, **kwargs):
        page = self.paginate_queryset(self.get_queryset())
        if page is not None:
            return self.get_paginated_response([_decision_projection(item) for item in page])
        return Response([_decision_projection(item) for item in self.get_queryset()])


class LeaveApprovalDetailView(HRMSMethodMixin, APIView):
    permission_map = {"GET": "hrms.leave.decide"}

    def get(self, request, pk):
        item = get_object_or_404(leave_requests_for(company=request.company,
            employees=decision_employees(company=request.company, actor=request.user)), pk=pk)
        return Response(_decision_projection(item))


class LeaveBalanceListView(HRMSMethodMixin, ListAPIView):
    permission_map = {"GET": "hrms.leave.view"}
    permission_any_map = {"GET": read_permissions("leave")}
    serializer_class = LeaveBalanceSerializer

    def get_queryset(self):
        selected_year = int(self.request.query_params.get("leave_year", _current_leave_year(self.request.company)))
        qs = leave_balances_for(
            company=self.request.company, employees=_employee_scope(self.request, resource="leave"),
        ).filter(leave_year=selected_year)
        employee_id = self.request.query_params.get("employee_id")
        if employee_id:
            qs = qs.filter(employee_id=employee_id)
        employees = _employee_scope(self.request, resource="leave").filter(employment_status=Employee.EmploymentStatus.ACTIVE)
        if employee_id:
            employees = employees.filter(pk=employee_id)
        ensure_leave_balances(company=self.request.company, employees=employees, leave_year=selected_year)
        return qs


class LeaveBalanceMeView(LeaveBalanceListView):
    permission_any_map = {"GET": ("hrms.leave.view_own", "hrms.leave.view")}

    def get_queryset(self):
        employee = get_object_or_404(_employee_scope(self.request, resource="leave", personal=True))
        selected_year = int(self.request.query_params.get("leave_year", _current_leave_year(self.request.company)))
        ensure_leave_balances(company=self.request.company, employees=(employee,), leave_year=selected_year)
        return LeaveBalance.objects.filter(company=self.request.company, employee=employee, leave_year=selected_year).select_related("employee", "leave_type")


class LeaveRequestListView(HRMSMethodMixin, ListCreateAPIView):
    pagination_class = AttendancePagination
    permission_map = {"GET": "hrms.leave.view", "POST": "hrms.leave.request"}
    permission_any_map = {"GET": read_permissions("leave")}
    serializer_class = LeaveRequestSerializer

    def get_queryset(self):
        qs = leave_requests_for(company=self.request.company, employees=_employee_scope(self.request, resource="leave"))
        if self.request.query_params.get("self") == "true":
            qs = qs.filter(employee__membership=self.request.company_membership)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        employee_id = self.request.query_params.get("employee_id")
        leave_type_id = self.request.query_params.get("leave_type_id")
        department_id = self.request.query_params.get("department_id")
        if employee_id:
            qs = qs.filter(employee_id=employee_id)
        if leave_type_id:
            qs = qs.filter(leave_type_id=leave_type_id)
        if department_id:
            qs = qs.filter(employee__department_id=department_id)
        date_from = _parse_date_filter(self.request.query_params.get("date_from"), "date_from")
        date_to = _parse_date_filter(self.request.query_params.get("date_to"), "date_to")
        if date_from:
            qs = qs.filter(end_date__gte=date_from)
        if date_to:
            qs = qs.filter(start_date__lte=date_to)
        return qs

    def get_serializer_context(self):
        return {"company": self.request.company, "actor": self.request.user}

    def create(self, request, *args, **kwargs):
        serializer = LeaveRequestCreateSerializer(data=request.data, context={"company": request.company})
        serializer.is_valid(raise_exception=True)
        employee = get_object_or_404(Employee, company=request.company, membership=request.company_membership,
            employment_status=Employee.EmploymentStatus.ACTIVE)
        try:
            leave_request = submit_leave_request(employee=employee, company=request.company,
                actor=request.user, **serializer.validated_data)
        except DjangoValidationError as exc:
            details = exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}
            return Response(details, status=status.HTTP_403_FORBIDDEN if "permission" in details else status.HTTP_400_BAD_REQUEST)
        visible = _employee_scope(request, resource="leave").filter(pk=employee.pk).exists()
        return Response(LeaveRequestSerializer(leave_request, context={"company": request.company}).data if visible else {"id": leave_request.pk, "status": leave_request.status}, status=status.HTTP_201_CREATED)


class LeaveReportingManagerListView(HRMSMethodMixin, APIView):
    """Managers an employee can pick for a leave request.

    Only active employees with platform access qualify, because managers
    receive leave emails. The caller is excluded.
    """
    permission_map = {"GET": "hrms.leave.request"}

    def get(self, request):
        get_object_or_404(Employee, company=request.company, membership=request.company_membership,
            employment_status=Employee.EmploymentStatus.ACTIVE)
        managers = (
            Employee.objects
            .filter(
                company=request.company,
                employment_status=Employee.EmploymentStatus.ACTIVE,
                membership__isnull=False,
                membership__status=CompanyMembership.Status.ACTIVE,
            )
            .exclude(membership=request.company_membership)
            .order_by("first_name", "last_name")
        )
        return Response([
            {"id": employee.pk, "name": f"{employee.first_name} {employee.last_name}".strip()}
            for employee in managers
        ])


class LeaveApprovalSummaryView(HRMSMethodMixin, APIView):
    """Counts of leave requests the caller is allowed to decide."""

    permission_map = {"GET": "hrms.leave.decide"}

    def get(self, request):
        counts = {
            row["status"]: row["total"]
            for row in leave_requests_for(company=request.company, employees=decision_employees(company=request.company, actor=request.user))
            .values("status")
            .annotate(total=Count("id"))
        }
        return Response({
            "pending": counts.get(LeaveRequest.Status.PENDING, 0),
            "approved": counts.get(LeaveRequest.Status.APPROVED, 0),
            "rejected": counts.get(LeaveRequest.Status.REJECTED, 0),
        })


class LeaveRequestDetailView(HRMSMethodMixin, APIView):
    permission_map = {"GET": "hrms.leave.view"}
    permission_any_map = {"GET": read_permissions("leave")}

    def get(self, request, pk):
        requests = leave_requests_for(company=request.company, employees=_employee_scope(request, resource="leave"))
        return Response(LeaveRequestSerializer(get_object_or_404(requests, pk=pk), context={"company": request.company}).data)


class LeaveDecisionView(HRMSMethodMixin, APIView):
    permission_map = {"POST": "hrms.leave.decide"}

    def post(self, request, pk, action):
        if action not in {"approve", "reject"}:
            raise Http404("Unknown leave action.")
        serializer = LeaveDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            leave_request = decide_leave_request(
                request_id=pk, company=request.company, actor=request.user,
                approve=action == "approve", **serializer.validated_data,
            )
        except LeaveRequest.DoesNotExist:
            raise Http404("Leave request not found.")
        except DjangoValidationError as exc:
            return Response(exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(LeaveRequestSerializer(leave_request).data if _employee_scope(request, resource="leave").filter(pk=leave_request.employee_id).exists() else {"id": leave_request.pk, "status": leave_request.status})


class LeaveCancelView(HRMSMethodMixin, APIView):
    permission_any_map = {"POST": ["hrms.leave.request", "hrms.leave.manage"]}

    def post(self, request, pk):
        can_cancel_approved = has_company_permission(user=request.user, company=request.company, permission="hrms.leave.manage")
        try:
            leave_request = cancel_leave_request(request_id=pk, company=request.company, actor=request.user, can_cancel_approved=can_cancel_approved)
        except LeaveRequest.DoesNotExist:
            raise Http404("Leave request not found.")
        except DjangoValidationError as exc:
            return Response(exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(LeaveRequestSerializer(leave_request).data if _employee_scope(request, resource="leave").filter(pk=leave_request.employee_id).exists() else {"id": leave_request.pk, "status": leave_request.status})
