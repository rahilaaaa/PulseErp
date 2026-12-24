from django.db import transaction
from rest_framework.generics import ListCreateAPIView, RetrieveUpdateAPIView

from .. import notifications
from ..models import CompanyHoliday, Department, Designation
from ..serializers.organization import CompanyHolidaySerializer, DepartmentSerializer, DesignationSerializer
from .base import CompanyScopedCrudMixin


class DepartmentListView(CompanyScopedCrudMixin, ListCreateAPIView):
    model = Department
    serializer_class = DepartmentSerializer
    permission_map = {"GET": "hrms.department.view", "POST": "hrms.department.manage"}


class DepartmentDetailView(CompanyScopedCrudMixin, RetrieveUpdateAPIView):
    model = Department
    serializer_class = DepartmentSerializer
    permission_map = {"GET": "hrms.department.view", "PATCH": "hrms.department.manage"}


class DesignationListView(CompanyScopedCrudMixin, ListCreateAPIView):
    model = Designation
    serializer_class = DesignationSerializer
    permission_map = {"GET": "hrms.designation.view", "POST": "hrms.designation.manage"}


class DesignationDetailView(CompanyScopedCrudMixin, RetrieveUpdateAPIView):
    model = Designation
    serializer_class = DesignationSerializer
    permission_map = {"GET": "hrms.designation.view", "PATCH": "hrms.designation.manage"}


class HolidayListView(CompanyScopedCrudMixin, ListCreateAPIView):
    model = CompanyHoliday
    serializer_class = CompanyHolidaySerializer
    permission_map = {"GET": "hrms.holiday.view", "POST": "hrms.holiday.manage"}

    @transaction.atomic
    def perform_create(self, serializer):
        holiday = serializer.save(company=self.request.company)
        notifications.holiday_announced(holiday, actor=self.request.user, created=True)


class HolidayDetailView(CompanyScopedCrudMixin, RetrieveUpdateAPIView):
    model = CompanyHoliday
    serializer_class = CompanyHolidaySerializer
    permission_map = {"GET": "hrms.holiday.view", "PATCH": "hrms.holiday.manage"}

    @transaction.atomic
    def perform_update(self, serializer):
        holiday = serializer.save()
        notifications.holiday_announced(holiday, actor=self.request.user, created=False)
