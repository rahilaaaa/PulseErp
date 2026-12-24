
from rest_framework import serializers

from apps.authorization.models import CompanyRole
from apps.invitations.models import Invitation, InvitationRole


class CreateInvitationSerializer(serializers.Serializer):
    email = serializers.EmailField()

    role_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=True,
        allow_empty=False,
        write_only=True,
    )

    def validate_email(self, value):
        return value.strip().lower()

    def validate_role_ids(self, role_ids):
        company = self.context["request"].company

        if len(role_ids) != len(set(role_ids)):
            raise serializers.ValidationError(
                "Duplicate role IDs are not allowed."
            )

        roles = list(
            CompanyRole.objects.filter(
                company=company,
                pk__in=role_ids,
            )
        )

        if len(roles) != len(role_ids):
            raise serializers.ValidationError(
                "One or more selected roles do not exist in this company."
            )

        if any(role.is_protected for role in roles):
            raise serializers.ValidationError(
                "Protected roles cannot be assigned through invitations."
            )

        return role_ids

    def validate(self, attrs):
        request = self.context["request"]

        if attrs["email"] == request.user.email.strip().lower():
            raise serializers.ValidationError({
                "email": "You cannot invite yourself."
            })

        return attrs


class InvitationRoleSerializer(serializers.ModelSerializer):
    role_id = serializers.IntegerField(
        source="role.id",
        read_only=True,
    )
    role_name = serializers.CharField(
        source="role.name",
        read_only=True,
    )
    role_slug = serializers.CharField(
        source="role.slug",
        read_only=True,
    )

    class Meta:
        model = InvitationRole
        fields = [
            "role_id",
            "role_name",
            "role_slug",
        ]


class InvitationSerializer(serializers.ModelSerializer):
    invited_by_email = serializers.EmailField(
        source="invited_by.email",
        read_only=True,
    )

    assigned_roles = InvitationRoleSerializer(
        source="role_assignments",
        many=True,
        read_only=True,
    )

    class Meta:
        model = Invitation
        fields = [
            "id",
            "email",
            "assigned_roles",
            "status",
            "invited_by_email",
            "expires_at",
            "accepted_at",
            "created_at",
        ]
        read_only_fields = fields


class AcceptInvitationSerializer(serializers.Serializer):
    token = serializers.CharField(
        write_only=True,
        trim_whitespace=True,
    )

    def validate_token(self, value):
        if not value.strip():
            raise serializers.ValidationError(
                "Invitation token is required."
            )

        return value.strip()




class ValidateInvitationSerializer(serializers.Serializer):
    token = serializers.CharField(
        write_only=True,
        trim_whitespace=True,
    )

    def validate_token(self, value):
        if not value.strip():
            raise serializers.ValidationError(
                "Invitation token is required."
            )

        return value.strip()


class AcceptNewUserInvitationSerializer(serializers.Serializer):
    token = serializers.CharField(
        write_only=True,
        trim_whitespace=True,
    )

    first_name = serializers.CharField(
        max_length=150,
        trim_whitespace=True,
    )

    last_name = serializers.CharField(
        max_length=150,
        trim_whitespace=True,
    )

    password = serializers.CharField(
        write_only=True,
        min_length=6,
        trim_whitespace=False,
    )

    def validate_token(self, value):
        if not value.strip():
            raise serializers.ValidationError(
                "Invitation token is required."
            )

        return value.strip()

    def validate_first_name(self, value):
        if not value.strip():
            raise serializers.ValidationError(
                "First name is required."
            )

        return value.strip()

    def validate_last_name(self, value):
        if not value.strip():
            raise serializers.ValidationError(
                "Last name is required."
            )

        return value.strip()
