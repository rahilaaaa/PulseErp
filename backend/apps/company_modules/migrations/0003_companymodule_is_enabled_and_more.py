
from django.conf import settings
from django.db import migrations, models


def enable_existing_installed_modules(apps, schema_editor):
    CompanyModule = apps.get_model("company_modules", "CompanyModule")

    CompanyModule.objects.filter(
        status="installed"
    ).update(is_enabled=True)


class Migration(migrations.Migration):

    dependencies = [
        ("companies", "0003_company_company_size"),
        (
            "company_modules",
            "0002_alter_companymodule_module_key_and_more",
        ),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="companymodule",
            name="is_enabled",
            field=models.BooleanField(default=False, db_index=True),
        ),
        migrations.RunPython(
            enable_existing_installed_modules,
            reverse_code=migrations.RunPython.noop,
        ),
        migrations.AddIndex(
            model_name="companymodule",
            index=models.Index(
                fields=["company", "is_enabled"],
                name="company_module_enabled_idx",
            ),
        ),
    ]
