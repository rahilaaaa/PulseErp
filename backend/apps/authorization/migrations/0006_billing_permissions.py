"""Register the core billing permissions and grant them to the protected Company Admin role.

Additive and idempotent: existing grants are never removed. Reverse removes only the two billing
grants from company-admin roles and deactivates the billing permission rows. Rows are not deleted,
because a deleted permission row would be unavailable to anything that later refers to it.

Deployment order: this migration must succeed before the permission-based billing guard is
deployed (see docs/audits/phase4-core-authorization-implementation.md).
"""

from django.db import migrations

BILLING_PERMISSIONS = (
    ("billing.view", "View Billing", "View company subscriptions and payment history."),
    ("billing.manage", "Manage Billing", "Start, renew and cancel subscriptions and make payments."),
)
BILLING_CODENAMES = tuple(codename for codename, _name, _description in BILLING_PERMISSIONS)
COMPANY_ADMIN_SLUG = "company-admin"


def register_billing_permissions(apps):
    Permission = apps.get_model("authorization", "Permission")
    permissions = {}

    for codename, name, description in BILLING_PERMISSIONS:
        permission, created = Permission.objects.get_or_create(
            codename=codename,
            defaults={
                "name": name,
                "description": description,
                "module_key": "core",
                "source": "core",
                "is_active": True,
            },
        )

        if not created:
            if permission.source != "core" or permission.module_key != "core":
                raise RuntimeError(
                    f"Permission '{codename}' is owned by another source; refusing to migrate."
                )
            permission.name = name
            permission.description = description
            permission.is_active = True
            permission.save(update_fields=["name", "description", "is_active", "updated_at"])

        permissions[codename] = permission

    return permissions


def grant_company_admin(apps, schema_editor=None):
    CompanyRole = apps.get_model("authorization", "CompanyRole")
    RolePermission = apps.get_model("authorization", "RolePermission")

    permissions = register_billing_permissions(apps)

    for role in CompanyRole.objects.filter(
        is_system=True,
        is_protected=True,
        slug=COMPANY_ADMIN_SLUG,
    ):
        for permission in permissions.values():
            RolePermission.objects.get_or_create(role=role, permission=permission)


def revoke_company_admin(apps, schema_editor=None):
    RolePermission = apps.get_model("authorization", "RolePermission")
    Permission = apps.get_model("authorization", "Permission")

    RolePermission.objects.filter(
        role__is_system=True,
        role__is_protected=True,
        role__slug=COMPANY_ADMIN_SLUG,
        permission__codename__in=BILLING_CODENAMES,
    ).delete()

    Permission.objects.filter(
        codename__in=BILLING_CODENAMES,
        source="core",
    ).update(is_active=False)


class Migration(migrations.Migration):

    dependencies = [
        ("authorization", "0005_remove_leave_decide_from_department_manager"),
    ]

    operations = [
        migrations.RunPython(grant_company_admin, revoke_company_admin),
    ]
