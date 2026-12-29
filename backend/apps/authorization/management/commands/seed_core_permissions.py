
from django.core.management.base import BaseCommand

from apps.authorization.models import Permission
from apps.authorization.services.permission_registration import register_permissions


CORE_PERMISSIONS = [
    {
        "codename": "dashboard.view",
        "name": "View Dashboard",
        "description": "Access the company dashboard.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "users.view",
        "name": "View Users",
        "description": "View company members.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "users.invite",
        "name": "Invite Users",
        "description": "Invite users to the company.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "users.update",
        "name": "Update Users",
        "description": "Update company membership details.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "users.deactivate",
        "name": "Deactivate Users",
        "description": "Suspend or remove company memberships.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "roles.view",
        "name": "View Roles",
        "description": "View company roles.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "roles.create",
        "name": "Create Roles",
        "description": "Create custom company roles.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "roles.update",
        "name": "Update Roles",
        "description": "Update custom company role names and descriptions.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "roles.permissions.view",
        "name": "View Role Permissions",
        "description": "View the permission catalog and role permission assignments.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "roles.permissions.update",
        "name": "Update Role Permissions",
        "description": "Assign and remove permissions from custom company roles.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "roles.delete",
        "name": "Delete Roles",
        "description": "Delete custom company roles.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "roles.assign",
        "name": "Assign Roles",
        "description": "Assign roles to company members.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "modules.view",
        "name": "View Modules",
        "description": "View available and installed company modules.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "modules.install",
        "name": "Install Modules",
        "description": "Install company modules.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "modules.uninstall",
        "name": "Uninstall Modules",
        "description": "Uninstall company modules.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "company.settings.view",
        "name": "View Company Settings",
        "description": "View company configuration.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "company.settings.update",
        "name": "Update Company Settings",
        "description": "Modify company configuration.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "billing.view",
        "name": "View Billing",
        "description": "View company subscriptions and payment history.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
    {
        "codename": "billing.manage",
        "name": "Manage Billing",
        "description": "Start, renew and cancel subscriptions and make payments.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },

     {
        "codename": "billing.create",
        "name": "Create Billing",
        "description": "Start new module subscriptions.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
  
    {
        "codename": "notifications.preferences.manage",
        "name": "Manage Notification Preferences",
        "description": "Change which notifications this user receives in the app and by email.",
        "module_key": "core",
        "source": Permission.Source.CORE,
    },
]


class Command(BaseCommand):
    help = "Register or update Pulse core permissions."

    def handle(self, *args, **options):
        permissions = register_permissions(CORE_PERMISSIONS)

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully registered {len(permissions)} core permissions."
            )
        )
