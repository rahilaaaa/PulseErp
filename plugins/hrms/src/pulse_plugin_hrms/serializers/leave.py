from rest_framework import serializers

from ..models import Employee, LeaveBalance, LeavePolicy, LeaveRequest, LeaveType


class LeaveTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeaveType
        fields = ["id", "name", "description", "is_paid", "annual_allocation", "requires_approval", "allow_negative_balance", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        qs = LeaveType.objects.filter(company=self.context["company"], name__iexact=value.strip())
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A leave type with this name already exists.")
        return value.strip()

    def validate_annual_allocation(self, value):
        if value < 0:
            raise serializers.ValidationError("Annual allocation cannot be negative.")
        return value


class LeavePolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = LeavePolicy
        fields = ["id", "leave_year_start_month", "leave_year_start_day", "exclude_weekends", "exclude_holidays", "allow_half_day", "allow_negative_balance", "allow_past_requests", "approval_required", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        month = attrs.get("leave_year_start_month", getattr(self.instance, "leave_year_start_month", 1))
        day = attrs.get("leave_year_start_day", getattr(self.instance, "leave_year_start_day", 1))
        try:
            import datetime
            datetime.date(2024, month, day)
        except (TypeError, ValueError) as exc:
            raise serializers.ValidationError({"leave_year_start_day": "Leave year start must be a valid calendar date."}) from exc
        return attrs


class LeaveBalanceSerializer(serializers.ModelSerializer):
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    available_days = serializers.SerializerMethodField()

    class Meta:
        model = LeaveBalance
        fields = ["id", "employee", "leave_type", "leave_type_name", "leave_year", "allocated_days", "used_days", "pending_days", "available_days"]
        read_only_fields = fields

    def get_available_days(self, obj):
        return obj.available_days


class LeaveRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    employee_department = serializers.CharField(source="employee.department.name", read_only=True, allow_null=True, default=None)
    reporting_manager_name = serializers.SerializerMethodField()
    history = serializers.SerializerMethodField()

    class Meta:
        model = LeaveRequest
        fields = ["id", "employee", "employee_name", "employee_department", "reporting_manager", "reporting_manager_name", "leave_type", "leave_type_name", "start_date", "end_date", "duration", "is_half_day", "half_day_period", "reason", "status", "submitted_at", "decided_at", "decided_by", "decision_comment", "history"]
        read_only_fields = ["id", "employee", "employee_name", "employee_department", "reporting_manager", "reporting_manager_name", "leave_type_name", "duration", "status", "submitted_at", "decided_at", "decided_by", "decision_comment", "history"]

    def get_employee_name(self, obj):
        return f"{obj.employee.first_name} {obj.employee.last_name}".strip()

    def get_reporting_manager_name(self, obj):
        manager = obj.reporting_manager
        if manager is None:
            return None
        return f"{manager.first_name} {manager.last_name}".strip()

    def get_history(self, obj):
        return [{"previous_status": item.previous_status, "new_status": item.new_status, "comment": item.comment, "created_at": item.created_at} for item in obj.history.all()]


class LeaveRequestCreateSerializer(serializers.Serializer):
    leave_type_id = serializers.IntegerField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    is_half_day = serializers.BooleanField(default=False)
    half_day_period = serializers.ChoiceField(choices=["morning", "afternoon"], required=False, allow_blank=True, default="")
    reason = serializers.CharField()
    # Optional; defaults to the employee's profile manager in the service.
    reporting_manager_id = serializers.IntegerField(required=False, allow_null=True)

    def validate(self, attrs):
        company = self.context["company"]
        try:
            leave_type = LeaveType.objects.get(pk=attrs["leave_type_id"], company=company)
        except LeaveType.DoesNotExist as exc:
            raise serializers.ValidationError({"leave_type_id": "Leave type does not belong to this company."}) from exc
        attrs.pop("leave_type_id", None)
        attrs["leave_type"] = leave_type

        manager_id = attrs.pop("reporting_manager_id", None)
        if manager_id is not None:
            try:
                attrs["reporting_manager"] = Employee.objects.get(pk=manager_id, company=company)
            except Employee.DoesNotExist as exc:
                raise serializers.ValidationError({"reporting_manager_id": "Reporting manager does not belong to this company."}) from exc
        return attrs


class LeaveDecisionSerializer(serializers.Serializer):
    comment = serializers.CharField(required=False, allow_blank=True, default="")
