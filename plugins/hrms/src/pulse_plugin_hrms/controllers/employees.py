from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.generics import ListAPIView, ListCreateAPIView, RetrieveUpdateAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.memberships.models import CompanyMembership

from ..models import Employee
from ..repositories import employees_with_relations
from ..serializers.employees import EmployeeSerializer, EmployeeWriteSerializer
from ..services.employees import link_employee_membership
from ..services.scope import read_permissions
from .base import HRMSMethodMixin, _employee_scope


class EmployeeCollectionView(HRMSMethodMixin, ListCreateAPIView):
    permission_map = {"GET": "hrms.employee.view", "POST": "hrms.employee.manage"}
    permission_any_map = {"GET": read_permissions("employee")}
    serializer_class = EmployeeSerializer

    def get_queryset(self):
        qs = employees_with_relations(company=self.request.company)
        return qs.filter(pk__in=_employee_scope(self.request))

    def get_serializer_class(self):
        return EmployeeWriteSerializer if self.request.method == "POST" else EmployeeSerializer

    def get_serializer_context(self):
        return {"company": self.request.company, "actor": self.request.user}

    def perform_create(self, serializer):
        serializer.save()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            self.perform_create(serializer)
        except DjangoValidationError as exc:
            details = exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}
            return Response(details, status=status.HTTP_403_FORBIDDEN if "permission" in details else status.HTTP_400_BAD_REQUEST)
        visible = _employee_scope(request).filter(pk=serializer.instance.pk).exists()
        return Response(
            EmployeeSerializer(serializer.instance, context=self.get_serializer_context()).data if visible else {"id": serializer.instance.pk, "created": True},
            status=status.HTTP_201_CREATED,
        )


class EmployeeDetailView(HRMSMethodMixin, RetrieveUpdateAPIView):
    permission_map = {"GET": "hrms.employee.view", "PATCH": "hrms.employee.manage"}
    permission_any_map = {"GET": read_permissions("employee")}
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        qs = employees_with_relations(company=self.request.company)
        if self.request.method == "PATCH":
            return qs
        return qs.filter(pk__in=_employee_scope(self.request))

    def get_serializer_class(self):
        return EmployeeWriteSerializer if self.request.method == "PATCH" else EmployeeSerializer

    def get_serializer_context(self):
        return {"company": self.request.company, "actor": self.request.user}

    def perform_update(self, serializer):
        serializer.save()

    def update(self, request, *args, **kwargs):
        try:
            response = super().update(request, *args, **kwargs)
        except DjangoValidationError as exc:
            details = exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}
            return Response(details, status=status.HTTP_403_FORBIDDEN if "permission" in details else status.HTTP_400_BAD_REQUEST)
        if not _employee_scope(request).filter(pk=self.kwargs["pk"]).exists():
            return Response({"id": self.kwargs["pk"], "updated": True})
        return response


class MyEmployeeView(HRMSMethodMixin, RetrieveUpdateAPIView):
    permission_map = {"GET": "hrms.employee.view", "PATCH": "hrms.employee.manage"}
    permission_any_map = {"GET": ("hrms.employee.view_own", "hrms.employee.view")}
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        qs = Employee.objects.select_related(
            "membership__user", "department", "designation", "reporting_manager"
        ).filter(company=self.request.company, membership=self.request.company_membership)
        if self.request.method == "GET":
            qs = qs.filter(pk__in=_employee_scope(self.request, personal=True))
        return get_object_or_404(qs)

    def get_serializer_class(self):
        return EmployeeWriteSerializer if self.request.method == "PATCH" else EmployeeSerializer

    def get_serializer_context(self):
        return {"company": self.request.company, "actor": self.request.user}

    def perform_update(self, serializer):
        serializer.save()

    def update(self, request, *args, **kwargs):
        try:
            response = super().update(request, *args, **kwargs)
        except DjangoValidationError as exc:
            details = exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}
            return Response(details, status=status.HTTP_403_FORBIDDEN if "permission" in details else status.HTTP_400_BAD_REQUEST)
        if not _employee_scope(request, personal=True).exists():
            return Response({"updated": True})
        return response


class EligibleMembershipListView(HRMSMethodMixin, ListAPIView):
    permission_map = {"GET": "hrms.employee.manage"}

    def get_queryset(self):
        return CompanyMembership.objects.filter(
            company=self.request.company,
            status=CompanyMembership.Status.ACTIVE,
        ).exclude(employee_records__isnull=False).select_related("user").order_by("user__first_name", "user__last_name")

    def list(self, request, *args, **kwargs):
        return Response([
            {"id": item.id, "user_id": item.user_id, "email": item.user.email, "first_name": item.user.first_name, "last_name": item.user.last_name}
            for item in self.get_queryset()
        ])


class LinkEmployeeMembershipView(HRMSMethodMixin, APIView):
    permission_map = {"POST": "hrms.employee.manage"}

    def post(self, request, pk):
        employee = get_object_or_404(Employee, pk=pk, company=request.company)
        membership_id = request.data.get("membership_id")
        membership = get_object_or_404(CompanyMembership.objects.select_related("user"), pk=membership_id, company=request.company)
        try:
            employee = link_employee_membership(employee=employee, membership=membership, actor=request.user)
        except DjangoValidationError as exc:
            details = exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}
            return Response(details, status=status.HTTP_403_FORBIDDEN if "permission" in details else status.HTTP_400_BAD_REQUEST)
        return Response(EmployeeSerializer(employee, context={"company": request.company}).data
            if _employee_scope(request).filter(pk=employee.pk).exists() else {"id": employee.pk, "linked": True})
