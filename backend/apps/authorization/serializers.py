from apps.authorization.reserved import is_reserved_role_slug
from django.utils.text import slugify
from rest_framework import serializers

from apps.authorization.catalog import (
    get_permission_category,
    get_permission_category_label,
)
from apps.authorization.access import has_company_permission
from apps.authorization.presentation import permission_presentation
from apps.authorization.models import (
    CompanyRole,
    Permission,
    RolePermission,
)


class PermissionSerializer(serializers.ModelSerializer):
    category = serializers.SerializerMethodField()
    category_label = serializers.SerializerMethodField()
    presentation = serializers.SerializerMethodField()

    def get_category(self, obj):
        return get_permission_category(obj)

    def get_category_label(self, obj):
        return get_permission_category_label(obj)

    def get_presentation(self, obj):
        return permission_presentation(obj)

    class Meta:
        model = Permission
        fields = [
            "id",
            "codename",
            "name",
            "description",
            "module_key",
            "source",
            "category",
            "category_label",
            "presentation",
        ]
        read_only_fields = fields


class CompanyRoleSerializer(serializers.ModelSerializer):
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = CompanyRole
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "is_system",
            "is_protected",
            "permissions",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_permissions(self, obj):
        request = self.context.get("request")
        company = getattr(request, "company", None) if request else None
        user = getattr(request, "user", None) if request else None
        if not (company and user and has_company_permission(
            user=user, company=company, permission="roles.permissions.view"
        )):
            return []

        permissions = (
            Permission.objects
            .filter(
                role_permissions__role=obj,
                is_active=True,
            )
            .order_by("module_key", "codename")
        )

        return PermissionSerializer(permissions, many=True).data


class CreateCompanyRoleSerializer(serializers.Serializer):
    name = serializers.CharField(
        max_length=100,
        trim_whitespace=True,
    )
    description = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
    )

    def validate_name(self, value):
        company = self.context.get("company")

        if not company:
            raise serializers.ValidationError(
                "Company context is required."
            )

        slug = slugify(value)

        if not slug:
            raise serializers.ValidationError(
                "Role name must contain valid characters."
            )

        if is_reserved_role_slug(slug):
            raise serializers.ValidationError(
                "This role name is reserved."
            )

        if CompanyRole.objects.filter(
            company=company,
            slug=slug,
        ).exists():
            raise serializers.ValidationError(
                "A role with this name already exists."
            )

        return value

    def create(self, validated_data):
        company = self.context["company"]
        name = validated_data["name"]

        return CompanyRole.objects.create(
            company=company,
            name=name,
            slug=slugify(name),
            description=validated_data.get("description", ""),
            is_system=False,
            is_protected=False,
        )



class UpdateCompanyRoleSerializer(serializers.Serializer):
    name = serializers.CharField(
        max_length=100,
        required=False,
        trim_whitespace=True,
    )

    description = serializers.CharField(
        required=False,
        allow_blank=True,
    )

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError(
                "Provide at least one field to update."
            )

        return attrs


class ReplaceRolePermissionsSerializer(serializers.Serializer):
    permission_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=True,
        allow_empty=True,
    )

    def validate_permission_ids(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError(
                "Duplicate permission IDs are not allowed."
            )

        return value

