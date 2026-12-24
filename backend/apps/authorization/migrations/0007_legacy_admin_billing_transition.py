"""Preserve billing access for existing ADMIN memberships after the billing guard becomes permission-based.

Before this change, an ADMIN membership (in any status) passed the role-name billing guard whenever
it was ACTIVE. Role-based grants are shared by every holder of a role, so granting billing to a
shared role would widen access. Instead this migration:

* creates one dedicated custom role per company that has ADMIN memberships;
* grants that role the two billing permissions;
* assigns it only to those ADMIN memberships, in that company.

The role is custom (not system, not protected), so it is visible and editable like any other custom
role. Any existing role with the same slug that is a system or protected role stops the migration,
because it would otherwise be silently repurposed.

Single-run: the forward step refuses to run if the reserved slug is already taken in a company, and the
reverse step removes only the grants and assignments it made (see revoke_legacy_admin_billing).
"""

from collections import defaultdict

from django.db import migrations

BILLING_CODENAMES = ("billing.view", "billing.manage")
LEGACY_ADMIN_ROLE_SLUG = "legacy-billing-administrators"
COMPANY_ADMIN_SLUG = "company-admin"
LEGACY_ADMIN_ROLE_NAME = "Legacy Billing Administrators"
LEGACY_ADMIN_ROLE_DESCRIPTION = (
    "Billing access kept for administrators who had it under the previous role-name rule."
)


def grant_legacy_admin_billing(apps, schema_editor=None):
    CompanyMembership = apps.get_model("memberships", "CompanyMembership")
    CompanyRole = apps.get_model("authorization", "CompanyRole")
    MembershipRole = apps.get_model("memberships", "MembershipRole")
    Permission = apps.get_model("authorization", "Permission")
    RolePermission = apps.get_model("authorization", "RolePermission")

    permissions = list(
        Permission.objects.filter(codename__in=BILLING_CODENAMES, is_active=True)
    )
    if len(permissions) != len(BILLING_CODENAMES):
        raise RuntimeError(
            "Billing permissions must be registered (migration authorization.0006) "
            "before the legacy administrator billing transition."
        )

    memberships_by_company = defaultdict(list)
    for membership_id, company_id in (
        CompanyMembership.objects.filter(role="admin").values_list("pk", "company_id")
    ):
        memberships_by_company[company_id].append(membership_id)

    granted = 0

    for company_id in sorted(memberships_by_company):
        # The slug is reserved for this migration (apps/authorization/reserved.py): users cannot create
        # or rename a role to it. A role already holding the slug therefore was not created by the
        # platform, so it is never reused or repurposed. The migration runs in a single transaction,
        # so this check cannot see a role left by a partial earlier run.
        if CompanyRole.objects.filter(company_id=company_id, slug=LEGACY_ADMIN_ROLE_SLUG).exists():
            raise RuntimeError(
                f"Company {company_id} already has a role with the reserved slug "
                f"'{LEGACY_ADMIN_ROLE_SLUG}'. Rename or remove that role, then run the migration again."
            )

        role = CompanyRole.objects.create(
            company_id=company_id,
            name=LEGACY_ADMIN_ROLE_NAME,
            slug=LEGACY_ADMIN_ROLE_SLUG,
            description=LEGACY_ADMIN_ROLE_DESCRIPTION,
            is_system=False,
            is_protected=False,
        )

        for permission in permissions:
            RolePermission.objects.get_or_create(role=role, permission=permission)

        for membership_id in memberships_by_company[company_id]:
            _membership_role, created = MembershipRole.objects.get_or_create(
                membership_id=membership_id,
                role=role,
            )
            if created:
                granted += 1

    return granted


def verify_billing_ready(apps, schema_editor=None):
    """Deployment gate, run as the last step of this migration.

    Aborts the migration (and so the deployment) unless billing permission rows are active core rows,
    every company's protected Company Admin role holds both billing grants, and every ADMIN membership
    holds the legacy billing role in its own company. Reads only; writes nothing.
    """
    Company = apps.get_model("companies", "Company")
    CompanyMembership = apps.get_model("memberships", "CompanyMembership")
    MembershipRole = apps.get_model("memberships", "MembershipRole")
    Permission = apps.get_model("authorization", "Permission")
    RolePermission = apps.get_model("authorization", "RolePermission")

    problems = []

    for codename in BILLING_CODENAMES:
        permission = Permission.objects.filter(codename=codename).first()
        if permission is None or not permission.is_active or permission.source != "core":
            problems.append(f"billing permission row not active core: {codename}")

    for company_id in Company.objects.values_list("pk", flat=True):
        held = set(
            RolePermission.objects.filter(
                role__company_id=company_id,
                role__is_system=True,
                role__is_protected=True,
                role__slug=COMPANY_ADMIN_SLUG,
                permission__codename__in=BILLING_CODENAMES,
            ).values_list("permission__codename", flat=True)
        )
        if held != set(BILLING_CODENAMES):
            problems.append(f"company {company_id}: protected Company Admin lacks a billing grant")

    for membership in CompanyMembership.objects.filter(role="admin").only("pk", "company_id"):
        has_role = MembershipRole.objects.filter(
            membership_id=membership.pk,
            role__company_id=membership.company_id,
            role__slug=LEGACY_ADMIN_ROLE_SLUG,
            role__is_system=False,
            role__is_protected=False,
        ).exists()
        if not has_role:
            problems.append(f"ADMIN membership {membership.pk}: legacy billing role missing")

    if problems:
        shown = problems[:20]
        extra = len(problems) - len(shown)
        raise RuntimeError(
            "Billing authorization is not ready; deployment must not continue. "
            + "; ".join(shown)
            + (f" (and {extra} more)" if extra else "")
        )


def revoke_legacy_admin_billing(apps, schema_editor=None):
    """Remove only what the forward migration granted.

    - Billing grants are removed from the legacy role. Any other permission an administrator added is kept.
    - Assignments are removed only for ADMIN memberships, which are the ones the forward migration assigned.
    - The role is deleted only when nothing else remains on it (no other permissions and no members).
    Roles, grants and memberships outside the legacy slug are never touched.
    """
    CompanyRole = apps.get_model("authorization", "CompanyRole")
    MembershipRole = apps.get_model("memberships", "MembershipRole")
    RolePermission = apps.get_model("authorization", "RolePermission")

    roles = CompanyRole.objects.filter(slug=LEGACY_ADMIN_ROLE_SLUG, is_system=False, is_protected=False)

    RolePermission.objects.filter(
        role__in=roles,
        permission__codename__in=BILLING_CODENAMES,
    ).delete()

    MembershipRole.objects.filter(
        role__in=roles,
        membership__role="admin",
    ).delete()

    for role in roles:
        has_other_permissions = RolePermission.objects.filter(role=role).exists()
        has_members = MembershipRole.objects.filter(role=role).exists()
        if not has_other_permissions and not has_members:
            role.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("authorization", "0006_billing_permissions"),
        ("memberships", "0004_membershiprole"),
        ("companies", "0002_company_address_line_1_company_address_line_2_and_more"),
    ]

    operations = [
        migrations.RunPython(grant_legacy_admin_billing, revoke_legacy_admin_billing),
        # Deployment gate: aborts this migration, and so the deployment, if billing is not ready.
        migrations.RunPython(verify_billing_ready, migrations.RunPython.noop),
    ]
