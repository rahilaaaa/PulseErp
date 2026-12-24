
from rest_framework import serializers

from apps.authorization.models import CompanyRole
from apps.memberships.models import CompanyMembership, MembershipRole


class AssignedRoleSerializer(serializers.ModelSerializer):
    """
    Read-only representation of a role assigned to a membership.
    """

    id = serializers.IntegerField(
        source="role.id",
        read_only=True,
    )

    name = serializers.CharField(
        source="role.name",
        read_only=True,
    )

    slug = serializers.CharField(
        source="role.slug",
        read_only=True,
    )

    class Meta:
        model = MembershipRole
        fields = [
            "id",
            "name",
            "slug",
        ]
        read_only_fields = fields


class CompanyMemberSerializer(serializers.ModelSerializer):
    """
    Read-only representation of a company membership.
    """

    user_id = serializers.IntegerField(
        source="user.id",
        read_only=True,
    )

    email = serializers.EmailField(
        source="user.email",
        read_only=True,
    )

    first_name = serializers.CharField(
        source="user.first_name",
        read_only=True,
    )

    last_name = serializers.CharField(
        source="user.last_name",
        read_only=True,
    )

    assigned_roles = AssignedRoleSerializer(
        source="role_assignments",
        many=True,
        read_only=True,
    )

    class Meta:
        model = CompanyMembership
        fields = [
            "id",
            "user_id",
            "email",
            "first_name",
            "last_name",
            "assigned_roles",
            "status",
            "joined_at",
            "created_at",
        ]
        read_only_fields = fields


class UpdateCompanyMemberSerializer(serializers.ModelSerializer):
    """
    Update membership role assignments and status.

    role_ids replaces all role assignments for this membership.
    """

    role_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        write_only=True,
        allow_empty=True,
    )

    status = serializers.ChoiceField(
        choices=[
            CompanyMembership.Status.ACTIVE,
            CompanyMembership.Status.SUSPENDED,
            CompanyMembership.Status.REMOVED,
        ],
        required=False,
    )

    class Meta:
        model = CompanyMembership
        fields = [
            "role_ids",
            "status",
        ]

    def validate_role_ids(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError(
                "Duplicate role IDs are not allowed."
            )

        return value

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError(
                "Provide at least one field to update."
            )

        return attrs
