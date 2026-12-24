from rest_framework import serializers

from ..models import AttendanceRecord


class AttendanceSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    worked_duration_seconds = serializers.IntegerField(read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = [
            "id", "employee", "employee_name", "attendance_date", "check_in_at",
            "check_out_at", "worked_duration_seconds", "status", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_employee_name(self, obj):
        return f"{obj.employee.first_name} {obj.employee.last_name}".strip()


class AttendanceCorrectionSerializer(serializers.Serializer):
    check_in_at = serializers.DateTimeField()
    check_out_at = serializers.DateTimeField(required=False, allow_null=True)
    reason = serializers.CharField(trim_whitespace=True)
