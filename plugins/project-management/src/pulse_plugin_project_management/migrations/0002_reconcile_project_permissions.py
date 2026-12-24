from django.db import migrations
from django.db.migrations.exceptions import IrreversibleError


LEGACY_MAP = {
    "projects.view": ("project_management.projects.view_all",),
    "projects.manage": (
        "project_management.projects.create",
        "project_management.projects.update",
    ),
    "project_management.projects.view": ("project_management.projects.view_all",),
    "project_management.projects.delete": ("project_management.projects.archive",),
    "project_management.tasks.view": ("project_management.tasks.view_all",),
    "project_management.tasks.delete": ("project_management.tasks.cancel",),
}

TARGET_NAMES = {
    "project_management.projects.view_all": "View all company projects",
    "project_management.projects.create": "Create projects",
    "project_management.projects.update": "Update projects",
    "project_management.projects.archive": "Archive projects",
    "project_management.tasks.view_all": "View all company tasks",
    "project_management.tasks.cancel": "Cancel tasks",
}

# These permissions keep their codenames and are activated by the new plugin
# manifest. Remove assignments to currently inactive legacy rows so syncing
# the plugin cannot turn ineffective grants into new access.
RETAINED_LEGACY_CODENAMES = (
    "project_management.projects.create",
    "project_management.projects.update",
    "project_management.tasks.create",
    "project_management.tasks.update",
    "project_management.tasks.assign",
    "project_management.reports.view",
)


def reconcile_project_permissions(apps, schema_editor):
    Permission = apps.get_model("authorization", "Permission")
    RolePermission = apps.get_model("authorization", "RolePermission")

    for codename in RETAINED_LEGACY_CODENAMES:
        permission = Permission.objects.filter(codename=codename).first()
        if permission is not None and not permission.is_active:
            RolePermission.objects.filter(permission_id=permission.pk).delete()

    for old_codename, new_codenames in LEGACY_MAP.items():
        old = Permission.objects.filter(codename=old_codename).first()
        if old is None:
            continue

        old_assignments = list(
            RolePermission.objects.filter(permission_id=old.pk).values_list("role_id", flat=True)
        )
        for new_codename in new_codenames:
            target = Permission.objects.filter(codename=new_codename).first()
            if target is None:
                target = Permission.objects.create(
                    codename=new_codename,
                    name=TARGET_NAMES[new_codename],
                    description="Migrated from the legacy company Projects permission.",
                    module_key="project_management",
                    source="plugin",
                    is_active=old.is_active,
                )
            elif target.module_key != "project_management" or target.source != "plugin":
                raise RuntimeError(
                    f"Cannot safely migrate '{old_codename}': '{new_codename}' "
                    "is already owned by another permission source."
                )

            # Preserve effective access only when the legacy permission was
            # active. Inactive grants were not effective before this migration.
            if old.is_active:
                for role_id in old_assignments:
                    RolePermission.objects.get_or_create(
                        role_id=role_id, permission_id=target.pk,
                    )

        RolePermission.objects.filter(permission_id=old.pk).delete()
        old.delete()



def reverse_reconciliation(apps, schema_editor):
    # A reverse migration cannot infer whether a role received the old broad
    # permission or one of the newly distinct capabilities. Keep the safe
    # forward migration irreversible rather than reconstructing grants poorly.
    raise IrreversibleError(
        "Project permission grants were reconciled into a more granular catalog."
    )


class Migration(migrations.Migration):
    dependencies = [
        ("authorization", "0005_remove_leave_decide_from_department_manager"),
        ("pulse_plugin_project_management", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(reconcile_project_permissions, reverse_reconciliation),
    ]
