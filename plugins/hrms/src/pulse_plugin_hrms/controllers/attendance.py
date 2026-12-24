from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import AttendanceRecord, Employee
from ..repositories import attendance_records_for
from ..serializers.attendance import AttendanceCorrectionSerializer, AttendanceSerializer
from ..services.attendance import attendance_date_for, check_in_employee, check_out_employee, correct_attendance
from ..services.scope import read_permissions
from .base import AttendancePagination, HRMSMethodMixin, _employee_scope, _parse_date_filter


class AttendanceSelfMixin(HRMSMethodMixin):
    def get_self_employee(self):
        return get_object_or_404(
            Employee.objects.filter(
                company=self.request.company,
                membership=self.request.company_membership,
                employment_status=Employee.EmploymentStatus.ACTIVE,
            ),
        )


class AttendanceCheckInView(AttendanceSelfMixin, APIView):
    permission_map = {"POST": "hrms.attendance.check_in"}

    def post(self, request):
        try:
            record = check_in_employee(company=request.company, membership=request.company_membership)
        except DjangoValidationError as exc:
            details = exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}
            return Response(details, status=status.HTTP_403_FORBIDDEN if "permission" in details else status.HTTP_400_BAD_REQUEST)
        visible = _employee_scope(request, resource="attendance", personal=True).exists()
        return Response(AttendanceSerializer(record).data if visible else {"id": record.pk,
            "status": record.status, "check_in_at": record.check_in_at}, status=status.HTTP_201_CREATED)


class AttendanceCheckOutView(AttendanceSelfMixin, APIView):
    permission_map = {"POST": "hrms.attendance.check_out"}

    def post(self, request):
        try:
            record = check_out_employee(company=request.company, membership=request.company_membership)
        except DjangoValidationError as exc:
            details = exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}
            return Response(details, status=status.HTTP_403_FORBIDDEN if "permission" in details else status.HTTP_400_BAD_REQUEST)
        visible = _employee_scope(request, resource="attendance", personal=True).exists()
        return Response(AttendanceSerializer(record).data if visible else {"id": record.pk,
            "status": record.status, "check_out_at": record.check_out_at})


class AttendanceSelfView(AttendanceSelfMixin, ListAPIView):
    permission_map = {"GET": "hrms.attendance.view"}
    permission_any_map = {"GET": ("hrms.attendance.view_own", "hrms.attendance.view")}
    serializer_class = AttendanceSerializer
    pagination_class = AttendancePagination

    def get_queryset(self):
        employee = self.get_self_employee()
        qs = AttendanceRecord.objects.filter(company=self.request.company, employee=employee).select_related("employee")
        date_from = _parse_date_filter(self.request.query_params.get("date_from"), "date_from")
        date_to = _parse_date_filter(self.request.query_params.get("date_to"), "date_to")
        if date_from and date_to and date_from > date_to:
            raise DRFValidationError({"date_to": "date_to must not be earlier than date_from."})
        if date_from:
            qs = qs.filter(attendance_date__gte=date_from)
        if date_to:
            qs = qs.filter(attendance_date__lte=date_to)
        return qs


class AttendanceListView(HRMSMethodMixin, ListAPIView):
    permission_map = {"GET": "hrms.attendance.view"}
    permission_any_map = {"GET": read_permissions("attendance")}
    serializer_class = AttendanceSerializer
    pagination_class = AttendancePagination

    def get_queryset(self):
        qs = attendance_records_for(
            company=self.request.company, employees=_employee_scope(self.request, resource="attendance"),
        )
        date_from = _parse_date_filter(self.request.query_params.get("date_from"), "date_from")
        date_to = _parse_date_filter(self.request.query_params.get("date_to"), "date_to")
        if date_from and date_to and date_from > date_to:
            raise DRFValidationError({"date_to": "date_to must not be earlier than date_from."})
        if date_from:
            qs = qs.filter(attendance_date__gte=date_from)
        if date_to:
            qs = qs.filter(attendance_date__lte=date_to)
        employee_id = self.request.query_params.get("employee_id")
        department_id = self.request.query_params.get("department_id")
        if employee_id:
            qs = qs.filter(employee_id=employee_id)
        if department_id:
            qs = qs.filter(employee__department_id=department_id)
        if self.request.query_params.get("open") in {"1", "true", "yes"}:
            qs = qs.filter(check_out_at__isnull=True)
        return qs


class AttendanceDetailView(AttendanceListView):
    def get_queryset(self):
        return super().get_queryset().filter(pk=self.kwargs["pk"])

    def get(self, request, pk):
        return Response(AttendanceSerializer(get_object_or_404(self.get_queryset(), pk=pk)).data)


class AttendanceCorrectionView(HRMSMethodMixin, APIView):
    permission_map = {"PATCH": "hrms.attendance.manage"}

    def patch(self, request, pk):
        record = get_object_or_404(AttendanceRecord.objects.filter(company=request.company), pk=pk)
        serializer = AttendanceCorrectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            record, _correction = correct_attendance(
                record=record,
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            details = exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}
            return Response(details, status=status.HTTP_403_FORBIDDEN if "permission" in details else status.HTTP_400_BAD_REQUEST)
        return Response(AttendanceSerializer(record).data if _employee_scope(request, resource="attendance").filter(pk=record.employee_id).exists() else {"id": record.pk, "corrected": True})


class AttendanceSummaryView(HRMSMethodMixin, APIView):
    permission_map = {"GET": "hrms.attendance.view"}
    permission_any_map = {"GET": read_permissions("attendance")}

    def get(self, request):
        requested = _parse_date_filter(request.query_params.get("date"), "date")
        selected_date = requested or attendance_date_for(request.company, timezone.now())
        qs = attendance_records_for(
            company=request.company, employees=_employee_scope(request, resource="attendance"),
        ).filter(attendance_date=selected_date)
        return Response({
            "date": selected_date,
            "present": qs.filter(status=AttendanceRecord.Status.PRESENT).values("employee_id").distinct().count(),
            "incomplete": qs.filter(status=AttendanceRecord.Status.INCOMPLETE).values("employee_id").distinct().count(),
            "absent": None,
            "absent_available": False,
            "total_active_employees": _employee_scope(request, resource="attendance").filter(employment_status=Employee.EmploymentStatus.ACTIVE).count(),
        })
