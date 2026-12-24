from django.db import migrations


LEGACY_PERMISSION_MAP = {
    "hrms.employees.view": "hrms.employee.view",
    "hrms.employees.create": "hrms.employee.manage",
    "hrms.employees.update": "hrms.employee.manage",
    "hrms.employees.delete": "hrms.employee.manage",
    "hrms.departments.view": "hrms.department.view",
    "hrms.departments.manage": "hrms.department.manage",
    "departments.view": "hrms.department.view",
    "departments.manage": "hrms.department.manage",
    "hrms.designations.view": "hrms.designation.view",
    "hrms.designations.manage": "hrms.designation.manage",
    "hrms.leave.apply": "hrms.leave.request",
    "hrms.leave.approve": "hrms.leave.decide",
    "hrms.shifts.view": "hrms.shift.view",
    "hrms.shifts.manage": "hrms.shift.manage",
    "hrms.payroll.process": "hrms.payroll.calculate",
}


def normalize_hrms_permissions(apps, schema_editor):
    Permission = apps.get_model("authorization", "Permission")
    RolePermission = apps.get_model("authorization", "RolePermission")

    for legacy_codename, canonical_codename in LEGACY_PERMISSION_MAP.items():
        legacy = Permission.objects.filter(codename=legacy_codename).first()
        if legacy is None:
            continue

        canonical = Permission.objects.filter(
            codename=canonical_codename,
        ).first()

        if canonical is None:
            legacy.codename = canonical_codename
            legacy.module_key = "hrms"
            legacy.source = "plugin"
            legacy.save(update_fields=["codename", "module_key", "source"])
            continue

        if canonical.module_key != "hrms" or canonical.source != "plugin":
            raise RuntimeError(
                f"Cannot normalize {legacy_codename}: "
                f"{canonical_codename} is owned by another source."
            )

        for assignment in RolePermission.objects.filter(
            permission_id=legacy.pk,
        ).iterator():
            RolePermission.objects.get_or_create(
                role_id=assignment.role_id,
                permission_id=canonical.pk,
            )

        RolePermission.objects.filter(permission_id=legacy.pk).delete()
        legacy.delete()


class Migration(migrations.Migration):
    dependencies = [
        ("authorization", "0003_remove_legacy_system_roles"),
    ]

    operations = [
        migrations.RunPython(
            normalize_hrms_permissions,
            migrations.RunPython.noop,
        ),
    ]
