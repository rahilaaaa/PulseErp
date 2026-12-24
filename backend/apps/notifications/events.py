from dataclasses import dataclass

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


@dataclass(frozen=True)
class Event:
    label: str
    module: str
    description: str
    email: bool = False
    mandatory: bool = False
    permission: str | None = None
    platform: bool = False


CORE_EVENTS = {
    # Users & roles
    "users.invitation_accepted": Event(
        "Invitations accepted", "core",
        "Someone you invited joined the company.",
        permission="membership.invite",
    ),
    "users.roles_changed": Event(
        "Your role changes", "core",
        "Your roles in a company changed.",
        mandatory=True,
    ),
    "users.membership_status": Event(
        "Your access changes", "core",
        "Your company access was suspended or restored.",
        email=True, mandatory=True,
    ),
    # Company
    "company.status_changed": Event(
        "Company status", "core",
        "The company was suspended or reactivated by Pulse.",
        email=True, mandatory=True, permission="company.settings.update",
    ),
    # Billing
    "billing.payment": Event(
        "Payments and renewals", "billing",
        "A subscription payment succeeded or a subscription renewed.",
        email=True, permission="billing.manage",
    ),
    "billing.problem": Event(
        "Billing problems", "billing",
        "A payment failed, or a subscription is expiring, expired or cancelled.",
        email=True, mandatory=True, permission="billing.manage",
    ),
    # Modules
    "modules.changed": Event(
        "Module changes", "core",
        "A module was installed, enabled, disabled or uninstalled.",
        permission="modules.configure",
    ),
    # Platform Admin
    "platform.company_registered": Event(
        "New companies", "platform",
        "A new company finished onboarding.",
        platform=True,
    ),
    "platform.payment_failed": Event(
        "Failed payments", "platform",
        "A company's subscription payment failed.",
        email=True, platform=True,
    ),
    "platform.webhook_failed": Event(
        "Failed webhooks", "platform",
        "A payment webhook could not be processed.",
        email=True, platform=True,
    ),
}


CORE_MODULE_LABELS = {"core": "Workspace", "billing": "Billing", "platform": "Platform"}


def build_event_catalog(manifests):
    events = CORE_EVENTS.copy()
    labels = CORE_MODULE_LABELS.copy()
    for manifest in manifests:
        if not manifest.notification_events:
            continue
        if manifest.key in labels:
            raise ImproperlyConfigured(f"Duplicate notification module '{manifest.key}'.")
        labels[manifest.key] = manifest.name
        for definition in manifest.notification_events:
            if definition.event_type in events:
                raise ImproperlyConfigured(f"Duplicate notification event '{definition.event_type}'.")
            events[definition.event_type] = Event(
                label=definition.label,
                module=manifest.key,
                description=definition.description,
                permission=definition.permission,
                email=definition.email,
                mandatory=definition.mandatory,
            )
    return events, labels


EVENTS, EVENT_MODULE_LABELS = build_event_catalog(settings.PULSE_PLUGIN_REGISTRY.get_all_plugins())
