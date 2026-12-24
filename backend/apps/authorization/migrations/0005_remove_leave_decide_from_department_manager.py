from django.db import migrations


def remove_leave_decide_from_department_manager(apps, schema_editor):
    """Leave decisions now belong to HR. Strip the permission from the
    existing Department Manager system roles; new companies get the
    updated template from the catalog."""
    Permission = apps.get_model("authorization", "Permission")
    RolePermission = apps.get_model("authorization", "RolePermission")

    permission_ids = Permission.objects.filter(
        codename="hrms.leave.decide",
    ).values_list("id", flat=True)

    RolePermission.objects.filter(
        role__is_system=True,
        role__slug="department_manager",
        permission_id__in=list(permission_ids),
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("authorization", "0004_normalize_hrms_permissions"),
    ]

    operations = [
        migrations.RunPython(
            remove_leave_decide_from_department_manager,
            migrations.RunPython.noop,
        ),
    ]
