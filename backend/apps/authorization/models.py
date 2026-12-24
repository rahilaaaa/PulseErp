
from django.db import models


class Permission(models.Model):
    """
    Global permission catalog.

    Permissions are registered by the Pulse platform or plugins.
    Company administrators cannot create or modify permission definitions.
    """

    class Source(models.TextChoices):
        CORE = "core", "Core"
        PLUGIN = "plugin", "Plugin"

    codename = models.CharField(
        max_length=100,
        unique=True,
    )

    name = models.CharField(
        max_length=150,
    )

    description = models.TextField(
        blank=True,
    )

    module_key = models.CharField(
        max_length=100,
        default="core",
        db_index=True,
    )

    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.CORE,
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "authorization_permissions"
        ordering = ["module_key", "codename"]

    def __str__(self):
        return self.codename


class CompanyRole(models.Model):
    """
    A role belonging to a specific company.

    System roles are provisioned by Pulse.
    Custom roles are created by authorized company administrators.
    """

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="roles",
    )

    name = models.CharField(
        max_length=100,
    )

    slug = models.SlugField(
        max_length=100,
    )

    description = models.TextField(
        blank=True,
    )

    is_system = models.BooleanField(
        default=False,
    )

    is_protected = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "authorization_company_roles"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "slug"],
                name="unique_company_role_slug",
            ),
        ]
        indexes = [
            models.Index(
                fields=["company", "is_system"],
                name="auth_role_company_system_idx",
            ),
        ]

    def __str__(self):
        return f"{self.name} - {self.company.name}"


class RolePermission(models.Model):
    """
    Assigns global permissions to company-specific roles.
    """

    role = models.ForeignKey(
        CompanyRole,
        on_delete=models.CASCADE,
        related_name="role_permissions",
    )

    permission = models.ForeignKey(
        Permission,
        on_delete=models.PROTECT,
        related_name="role_permissions",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "authorization_role_permissions"
        constraints = [
            models.UniqueConstraint(
                fields=["role", "permission"],
                name="unique_role_permission",
            ),
        ]
        indexes = [
            models.Index(
                fields=["permission", "role"],
                name="auth_permission_role_idx",
            ),
        ]

    def __str__(self):
        return f"{self.role.slug} - {self.permission.codename}"
