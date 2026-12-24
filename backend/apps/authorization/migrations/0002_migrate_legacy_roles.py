
from django.db import migrations


ROLE_DEFINITIONS = {
    "owner": {
        "name": "Company Admin",
        "slug": "company-admin",
        "is_system": True,
        "is_protected": True,
    },
    "admin": {
        "name": "Legacy Admin",
        "slug": "legacy-admin",
        "is_system": True,
        "is_protected": False,
    },
    "member": {
        "name": "Basic Member",
        "slug": "basic-member",
        "is_system": True,
        "is_protected": False,
    },
}


def migrate_legacy_roles(apps, schema_editor):
    Company = apps.get_model("companies", "Company")
    CompanyRole = apps.get_model("authorization", "CompanyRole")
    CompanyMembership = apps.get_model("memberships", "CompanyMembership")
    MembershipRole = apps.get_model("memberships", "MembershipRole")
    Invitation = apps.get_model("invitations", "Invitation")
    InvitationRole = apps.get_model("invitations", "InvitationRole")

    db_alias = schema_editor.connection.alias

    # Create the three company-specific system roles.
    roles_by_company = {}

    for company in Company.objects.using(db_alias).iterator():
        company_roles = {}

        for legacy_role, definition in ROLE_DEFINITIONS.items():
            role, _ = CompanyRole.objects.using(db_alias).get_or_create(
                company_id=company.pk,
                slug=definition["slug"],
                defaults={
                    "name": definition["name"],
                    "description": "",
                    "is_system": definition["is_system"],
                    "is_protected": definition["is_protected"],
                },
            )

            company_roles[legacy_role] = role

        roles_by_company[company.pk] = company_roles

    # Migrate every membership, regardless of its status.
    for membership in CompanyMembership.objects.using(db_alias).iterator():
        company_roles = roles_by_company.get(membership.company_id)

        if company_roles is None:
            raise RuntimeError(
                f"No system roles found for company {membership.company_id}"
            )

        role = company_roles.get(membership.role)

        if role is None:
            raise RuntimeError(
                f"Unsupported legacy membership role: {membership.role}"
            )

        MembershipRole.objects.using(db_alias).get_or_create(
            membership_id=membership.pk,
            role_id=role.pk,
        )

    # Migrate every invitation, including historical invitations.
    for invitation in Invitation.objects.using(db_alias).iterator():
        company_roles = roles_by_company.get(invitation.company_id)

        if company_roles is None:
            raise RuntimeError(
                f"No system roles found for company {invitation.company_id}"
            )

        role = company_roles.get(invitation.role)

        if role is None:
            raise RuntimeError(
                f"Unsupported legacy invitation role: {invitation.role}"
            )

        InvitationRole.objects.using(db_alias).get_or_create(
            invitation_id=invitation.pk,
            role_id=role.pk,
        )


def reverse_migration(apps, schema_editor):
    CompanyRole = apps.get_model("authorization", "CompanyRole")
    MembershipRole = apps.get_model("memberships", "MembershipRole")
    InvitationRole = apps.get_model("invitations", "InvitationRole")

    db_alias = schema_editor.connection.alias

    slugs = [definition["slug"] for definition in ROLE_DEFINITIONS.values()]

    system_roles = CompanyRole.objects.using(db_alias).filter(
        slug__in=slugs,
        is_system=True,
    )

    role_ids = list(system_roles.values_list("pk", flat=True))

    MembershipRole.objects.using(db_alias).filter(
        role_id__in=role_ids
    ).delete()

    InvitationRole.objects.using(db_alias).filter(
        role_id__in=role_ids
    ).delete()

    system_roles.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("authorization", "0001_initial"),
        ("memberships", "0004_membershiprole"),
        ("invitations", "0004_invitationrole"),
    ]

    operations = [
        migrations.RunPython(
            migrate_legacy_roles,
            reverse_migration,
        ),
    ]
