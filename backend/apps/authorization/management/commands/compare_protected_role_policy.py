"""Read-only comparison of protected Company Admin grants with current policy.

This command does not provision, synchronize, or lock rows. Persistent database
access still requires separate approval even though the command reads only.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.authorization.services.provisioning import SYSTEM_ROLE_DEFINITIONS
from apps.companies.models import Company


class Command(BaseCommand):
    help = "Read-only comparison of each company's protected Company Admin grants with policy."

    def add_arguments(self, parser):
        parser.add_argument("--expect-database", required=True)

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), current_setting('default_transaction_read_only')")
            database_name, read_only = cursor.fetchone()
        if database_name != options["expect_database"] or read_only != "on":
            raise CommandError("Refusing: database identity or server-enforced read-only mode does not match.")

        expected = set(SYSTEM_ROLE_DEFINITIONS["owner"]["permissions"])
        problems = []
        checked = 0

        registered = {row.codename: row for row in Permission.objects.filter(codename__in=expected)}
        for codename in sorted(expected):
            row = registered.get(codename)
            if row is None or not row.is_active or row.source != Permission.Source.CORE or row.module_key != "core":
                problems.append(f"policy permission is not an active core row: {codename}")

        for company_id in Company.objects.order_by("pk").values_list("pk", flat=True).iterator():
            role = CompanyRole.objects.filter(company_id=company_id, slug="company-admin").first()
            if role is None:
                problems.append(f"company {company_id}: Company Admin role missing")
                continue
            if not role.is_system or not role.is_protected:
                problems.append(f"company {company_id}: Company Admin role is not protected system role")
                continue

            actual = set(RolePermission.objects.filter(role=role).values_list(
                "permission__codename", flat=True,
            ))
            missing = sorted(expected - actual)
            extra = sorted(actual - expected)
            checked += 1
            if missing or extra:
                problems.append(
                    f"company {company_id}: missing={missing}; extra={extra}"
                )

        self.stdout.write(f"Protected roles compared: {checked}")
        self.stdout.write(f"Policy grants per role: {len(expected)}")
        if problems:
            for problem in problems:
                self.stdout.write(self.style.ERROR(f"FAIL: {problem}"))
            raise CommandError(f"Protected-role policy comparison found {len(problems)} problem(s).")
        self.stdout.write(self.style.SUCCESS("Protected-role grants match policy."))
