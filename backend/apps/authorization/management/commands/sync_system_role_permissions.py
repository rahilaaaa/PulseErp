
from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.authorization.services.provisioning import SYSTEM_ROLE_DEFINITIONS
from apps.companies.models import Company


# Single source of truth: the same policy provisioning applies to new companies.
ROLE_PERMISSION_MAP = {
    "company-admin": set(SYSTEM_ROLE_DEFINITIONS["owner"]["permissions"]),
    
}


class Command(BaseCommand):
    help = "Synchronize permissions assigned to company system roles."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report planned changes without modifying role assignments.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        company_count = Company.objects.count()

        if company_count == 0:
            self.stdout.write(
                self.style.WARNING("No companies found. Nothing to synchronize.")
            )
            return

        # Validate all required permissions before modifying role assignments.
        required_codenames = set().union(*ROLE_PERMISSION_MAP.values())

        permissions = {
            permission.codename: permission
            for permission in Permission.objects.filter(
                codename__in=required_codenames,
                source=Permission.Source.CORE,
                module_key="core",
                is_active=True,
            )
        }

        missing = required_codenames - permissions.keys()

        if missing:
            raise CommandError(
                "Required active core permissions are missing: "
                + ", ".join(sorted(missing))
            )

        roles = list(
            CompanyRole.objects.select_for_update()
            .filter(slug__in=ROLE_PERMISSION_MAP)
            .order_by("company_id", "slug")
        )

        role_counts = Counter(role.slug for role in roles)

        # Every company must have exactly one of each expected system role.
        expected_count = company_count

        for slug in ROLE_PERMISSION_MAP:
            if role_counts[slug] != expected_count:
                raise CommandError(
                    f"Expected {expected_count} '{slug}' roles, "
                    f"but found {role_counts[slug]}. No assignments were changed."
                )

        for role in roles:
            if not role.is_system:
                raise CommandError(
                    f"Role '{role.slug}' for company {role.company_id} "
                    "is not marked as a system role."
                )

            if role.slug == "company-admin" and not role.is_protected:
                raise CommandError(
                    f"Company Admin role for company {role.company_id} "
                    "is not protected."
                )

        created_count = 0
        removed_count = 0

        for role in roles:
            allowed_codenames = ROLE_PERMISSION_MAP[role.slug]

            allowed_permission_ids = {
                permissions[codename].pk
                for codename in allowed_codenames
            }

            existing = RolePermission.objects.filter(role=role)

            # Remove permissions that are not part of the defined policy.
            stale = existing.exclude(
                permission_id__in=allowed_permission_ids
            )

            stale_count = stale.count()
            removed_count += stale_count

            # Add missing permissions without creating duplicates.
            existing_ids = set(
                existing.values_list("permission_id", flat=True)
            )

            missing_ids = allowed_permission_ids - existing_ids

            if not dry_run:
                stale.delete()
                RolePermission.objects.bulk_create(
                    [
                        RolePermission(
                            role=role,
                            permission_id=permission_id,
                        )
                        for permission_id in missing_ids
                    ],
                    ignore_conflicts=True,
                )

            created_count += len(missing_ids)

        if dry_run:
            self.stdout.write(
                self.style.WARNING("Dry run only: no role assignments were changed.")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    "System role permissions synchronized successfully."
                )
            )
        self.stdout.write(f"Companies: {company_count}")
        self.stdout.write(f"Roles processed: {len(roles)}")
        self.stdout.write(f"Permission assignments created: {created_count}")
        self.stdout.write(f"Permission assignments removed: {removed_count}")
