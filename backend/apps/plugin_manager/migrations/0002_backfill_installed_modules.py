
from django.db import migrations


def backfill_installed_modules(apps, schema_editor):
    ModuleCatalog = apps.get_model("plugin_manager", "ModuleCatalog")
    CompanyModule = apps.get_model("company_modules", "CompanyModule")

    db_alias = schema_editor.connection.alias

    installed_keys = (
        CompanyModule.objects.using(db_alias)
        .filter(status="installed")
        .values_list("module_key", flat=True)
        .distinct()
    )

    for module_key in installed_keys:
        catalog, created = ModuleCatalog.objects.using(db_alias).get_or_create(
            key=module_key,
            defaults={
                "name": module_key.replace("_", " ").title(),
                "description": "",
                "version": "",
                "status": "available",
                "is_registered": False,
            },
        )

        # Preserve an existing administrator decision if it is
        # already something other than COMING_SOON.
        if not created and catalog.status == "coming_soon":
            catalog.status = "available"
            catalog.save(
                using=db_alias,
                update_fields=["status"],
            )


class Migration(migrations.Migration):

    dependencies = [
        ("plugin_manager", "0001_initial"),
        ("company_modules", "0002_alter_companymodule_module_key_and_more"),
    ]

    operations = [
        migrations.RunPython(
            backfill_installed_modules,
            migrations.RunPython.noop,
        ),
    ]
    