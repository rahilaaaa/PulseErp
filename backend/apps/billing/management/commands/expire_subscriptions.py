from django.core.management.base import BaseCommand

from apps.billing.services.subscriptions import expire_due_subscriptions


class Command(BaseCommand):
    help = "Expire due module subscriptions and revoke their paid entitlement."

    def handle(self, *args, **options):
        expired = expire_due_subscriptions()
        self.stdout.write(self.style.SUCCESS(f"Expired {len(expired)} subscription(s)."))
