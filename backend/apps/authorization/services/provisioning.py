
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.authorization.models import (
    CompanyRole,
    Permission,
    RolePermission,
)
from apps.companies.models import Company
from apps.memberships.models import (
    CompanyMembership,
    MembershipRole,
)


SYSTEM_ROLE_DEFINITIONS = {
    "owner": {
        "name": "Company Admin",
        "slug": "company-admin",
        "is_system": True,
        "is_protected": True,
        "permissions": {
            "dashboard.view",
            "users.view",
            "users.invite",
            "users.update",
            "users.deactivate",
            "roles.view",
            "roles.create",
            "roles.update",
            "roles.delete",
            "roles.assign",
            "roles.permissions.view",
            "roles.permissions.update",
            "modules.view",
            "modules.install",
            "modules.uninstall",
            "company.settings.view",
            "company.settings.update",
            "billing.view",
            "billing.manage",
            "billing.create",
            "notifications.preferences.manage",
        },
    },
   
}


@transaction.atomic
def provision_company_system_roles(*, company):
    """
    Create and synchronize the protected Company Admin system role.

    Automatically assign Company Admin to company owners only.
    Other memberships must receive custom roles through role management.
    """

    locked_company = (
        Company.objects
        .select_for_update()
        .get(pk=company.pk)
    )

    # Validate every required permission before modifying anything.
    required_codenames = set().union(
        *(
            definition["permissions"]
            for definition in SYSTEM_ROLE_DEFINITIONS.values()
        )
    )

    permissions = {
        permission.codename: permission
        for permission in (
            Permission.objects
            .select_for_update()
            .filter(
                codename__in=required_codenames,
                source=Permission.Source.CORE,
                module_key="core",
                is_active=True,
            )
        )
    }

    missing_permissions = required_codenames - permissions.keys()

    if missing_permissions:
        raise ValidationError(
            "Required active core permissions are missing: "
            + ", ".join(sorted(missing_permissions))
            + ". Run seed_core_permissions before provisioning."
        )

    roles_by_legacy_role = {}

    # Create and synchronize the Company Admin system role.
    for legacy_role, definition in SYSTEM_ROLE_DEFINITIONS.items():
        role, created = CompanyRole.objects.get_or_create(
            company=locked_company,
            slug=definition["slug"],
            defaults={
                "name": definition["name"],
                "description": "",
                "is_system": definition["is_system"],
                "is_protected": definition["is_protected"],
            },
        )

        # Never silently convert a custom role into a system role.
        if not created:
            if (
                not role.is_system
                or role.is_protected != definition["is_protected"]
            ):
                raise ValidationError(
                    f"Role '{definition['slug']}' already exists "
                    "with incompatible system-role settings."
                )

        expected_permission_ids = {
            permissions[codename].pk
            for codename in definition["permissions"]
        }

        existing_permission_ids = set(
            RolePermission.objects.filter(
                role=role,
            ).values_list(
                "permission_id",
                flat=True,
            )
        )

        # Remove stale permissions from the system role.
        RolePermission.objects.filter(
            role=role,
        ).exclude(
            permission_id__in=expected_permission_ids,
        ).delete()

        # Add missing permissions.
        missing_ids = (
            expected_permission_ids - existing_permission_ids
        )

        RolePermission.objects.bulk_create(
            [
                RolePermission(
                    role=role,
                    permission_id=permission_id,
                )
                for permission_id in missing_ids
            ],
            ignore_conflicts=True,
        )

        roles_by_legacy_role[legacy_role] = role

    # Assign the protected Company Admin role to owners only.
    company_admin_role = roles_by_legacy_role["owner"]

    owners = (
        CompanyMembership.objects
        .select_for_update()
        .filter(
            company=locked_company,
            role=CompanyMembership.Role.OWNER,
        )
    )

    for membership in owners:
        MembershipRole.objects.get_or_create(
            membership=membership,
            role=company_admin_role,
        )

    return roles_by_legacy_role
