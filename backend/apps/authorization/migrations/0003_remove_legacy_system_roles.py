
from django.db import migrations


LEGACY_ROLE_SLUGS = (
    "legacy-admin",
    "basic-member",
)


def remove_legacy_system_roles(apps, schema_editor):
    CompanyRole = apps.get_model("authorization", "CompanyRole")
    MembershipRole = apps.get_model("memberships", "MembershipRole")
    InvitationRole = apps.get_model("invitations", "InvitationRole")

    db_alias = schema_editor.connection.alias

    # Only target the two legacy system roles.
    legacy_roles = CompanyRole.objects.using(db_alias).filter(
        slug__in=LEGACY_ROLE_SLUGS,
        is_system=True,
    )

    legacy_role_ids = list(
        legacy_roles.values_list("pk", flat=True)
    )

    if not legacy_role_ids:
        return

    # Remove protected membership assignments first.
    MembershipRole.objects.using(db_alias).filter(
        role_id__in=legacy_role_ids,
    ).delete()

    # Remove protected invitation assignments.
    InvitationRole.objects.using(db_alias).filter(
        role_id__in=legacy_role_ids,
    ).delete()

    # RolePermission records are deleted through CASCADE.
    legacy_roles.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("authorization", "0002_migrate_legacy_roles"),
    ]

    operations = [
        migrations.RunPython(remove_legacy_system_roles),
    ]
