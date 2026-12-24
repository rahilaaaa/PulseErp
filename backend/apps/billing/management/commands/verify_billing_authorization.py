"""Read-only deployment gate for permission-based billing authorization.

Run before the permission-based billing guard is deployed, and after the authorization migrations
have run. The command writes nothing. It fails (non-zero exit) if any check does not pass:

* both billing permission rows exist, are active and are core permissions;
* every company's protected Company Admin role holds both billing grants;
* every ADMIN membership holds the legacy billing role for its company.

Output contains counts and company ids only. It never prints names, emails or role members.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole

BILLING_CODENAMES = ("billing.view", "billing.manage")
COMPANY_ADMIN_SLUG = "company-admin"
LEGACY_ADMIN_ROLE_SLUG = "legacy-billing-administrators"


class Command(BaseCommand):
    help = "Read-only check that billing permission rows and grants are ready for permission-based enforcement."

    def handle(self, *args, **options):
        problems = []

        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('default_transaction_read_only')")
            read_only = cursor.fetchone()[0]

        rows = {
            permission.codename: permission
            for permission in Permission.objects.filter(codename__in=BILLING_CODENAMES)
        }
        for codename in BILLING_CODENAMES:
            permission = rows.get(codename)
            if permission is None:
                problems.append(f"missing permission row: {codename}")
            elif not permission.is_active or permission.source != Permission.Source.CORE:
                problems.append(f"permission row not active core: {codename}")

        companies_total = Company.objects.count()
        companies_missing_grant = 0
        for company_id in Company.objects.values_list("pk", flat=True).iterator():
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
                companies_missing_grant += 1

        if companies_missing_grant:
            problems.append(
                f"{companies_missing_grant} of {companies_total} companies lack a billing grant on Company Admin"
            )

        admin_memberships = CompanyMembership.objects.filter(role=CompanyMembership.Role.ADMIN)
        admin_total = admin_memberships.count()
        admins_without_legacy_role = _admins_without_legacy_role()

        if admins_without_legacy_role:
            problems.append(
                f"{admins_without_legacy_role} of {admin_total} ADMIN memberships lack the legacy billing role"
            )

        self.stdout.write(f"Read-only session: {read_only}")
        self.stdout.write(f"Companies checked: {companies_total}")
        self.stdout.write(f"ADMIN memberships checked: {admin_total}")
        self.stdout.write(f"Billing permission rows present: {len(rows)} of {len(BILLING_CODENAMES)}")

        if problems:
            for problem in problems:
                self.stdout.write(self.style.ERROR(f"FAIL: {problem}"))
            raise CommandError("Billing authorization is not ready for permission-based enforcement.")

        self.stdout.write(self.style.SUCCESS("Billing authorization is ready for permission-based enforcement."))


def _admins_without_legacy_role():
    """Count ADMIN memberships with no legacy billing role in their own company."""
    count = 0
    for membership in CompanyMembership.objects.filter(role=CompanyMembership.Role.ADMIN).only("pk", "company_id").iterator():
        has_role = MembershipRole.objects.filter(
            membership_id=membership.pk,
            role__company_id=membership.company_id,
            role__slug=LEGACY_ADMIN_ROLE_SLUG,
            role__is_system=False,
            role__is_protected=False,
        ).exists()
        if not has_role:
            count += 1
    return count
