from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from ..models import Department, Designation, Employee
from ..services.employees import create_employee, update_employee, validate_employee_relationships


class EmployeeSerializer(serializers.ModelSerializer):
    membership_id = serializers.IntegerField(source="membership.id", read_only=True, allow_null=True)
    email = serializers.EmailField(source="membership.user.email", read_only=True, allow_null=True)
    department_name = serializers.CharField(source="department.name", read_only=True, allow_null=True)
    designation_name = serializers.CharField(source="designation.name", read_only=True, allow_null=True)
    reporting_manager_name = serializers.SerializerMethodField()

    class Meta:
        model = Employee
        fields = [
            "id", "employee_number", "first_name", "last_name", "email",
            "membership_id", "department", "department_name", "designation",
            "designation_name", "reporting_manager", "reporting_manager_name",
            "joining_date", "employment_status", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "email", "membership_id", "department_name", "designation_name", "reporting_manager_name", "created_at", "updated_at"]

    def get_reporting_manager_name(self, obj):
        if not obj.reporting_manager:
            return None
        return f"{obj.reporting_manager.first_name} {obj.reporting_manager.last_name}".strip()


class EmployeeWriteSerializer(serializers.Serializer):
    membership_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    department_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    designation_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    reporting_manager_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    employee_number = serializers.CharField(max_length=50)
    first_name = serializers.CharField(max_length=150, required=False)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    joining_date = serializers.DateField()
    employment_status = serializers.ChoiceField(choices=Employee.EmploymentStatus.choices, required=False, default=Employee.EmploymentStatus.ACTIVE)

    def validate_employee_number(self, value):
        if self.instance and value.strip() != self.instance.employee_number:
            raise serializers.ValidationError("Employee ID cannot be changed.")
        qs = Employee.objects.filter(company=self.context["company"], employee_number=value.strip())
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("An employee with this number already exists.")
        return value.strip()

    def _resolve(self, model, key):
        value = self.initial_data.get(key)
        if value in (None, ""):
            return None
        try:
            return model.objects.get(pk=value, company=self.context["company"])
        except model.DoesNotExist as exc:
            raise serializers.ValidationError({key: "Selected record does not belong to this company."}) from exc

    def validate(self, attrs):
        if "membership_id" in self.initial_data or not self.instance:
            attrs["membership"] = self._resolve_membership()
        if "department_id" in self.initial_data or not self.instance:
            attrs["department"] = self._resolve(Department, "department_id")
        if "designation_id" in self.initial_data or not self.instance:
            attrs["designation"] = self._resolve(Designation, "designation_id")
        if "reporting_manager_id" in self.initial_data or not self.instance:
            attrs["reporting_manager"] = self._resolve(Employee, "reporting_manager_id")
        department = attrs.get("department", getattr(self.instance, "department", None))
        designation = attrs.get("designation", getattr(self.instance, "designation", None))
        if department and not department.is_active:
            raise serializers.ValidationError({"department_id": "Department is inactive."})
        if designation and not designation.is_active:
            raise serializers.ValidationError({"designation_id": "Designation is inactive."})
        try:
            validate_employee_relationships(
                company=self.context["company"],
                membership=attrs.get("membership", getattr(self.instance, "membership", None)),
                department=department,
                designation=designation,
                reporting_manager=attrs.get("reporting_manager", getattr(self.instance, "reporting_manager", None)),
                employee=self.instance,
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc
        membership = attrs.get("membership", getattr(self.instance, "membership", None))
        if membership is None and not attrs.get("first_name") and not self.instance:
            raise serializers.ValidationError({"first_name": "First name is required without a membership."})
        return attrs

    def _resolve_membership(self):
        value = self.initial_data.get("membership_id")
        if value in (None, ""):
            return None
        from apps.memberships.models import CompanyMembership
        try:
            return CompanyMembership.objects.select_related("user").get(pk=value, company=self.context["company"])
        except CompanyMembership.DoesNotExist as exc:
            raise serializers.ValidationError({"membership_id": "Selected membership does not belong to this company."}) from exc

    def create(self, validated_data):
        for key in ("membership_id", "department_id", "designation_id", "reporting_manager_id"):
            validated_data.pop(key, None)
        return create_employee(company=self.context["company"], validated_data=validated_data, actor=self.context.get("actor"))

    def update(self, instance, validated_data):
        for key in ("membership_id", "department_id", "designation_id", "reporting_manager_id"):
            validated_data.pop(key, None)
        return update_employee(employee=instance, validated_data=validated_data, actor=self.context.get("actor"))
