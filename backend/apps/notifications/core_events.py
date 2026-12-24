import logging

from django.db import transaction

from .realtime import push_permissions_changed
from .services import notify, platform_admin_users, users_with_permission


logger = logging.getLogger(__name__)


def _name(user):
    return user.get_full_name() or user.email


def _module_name(module_key):
    from apps.plugin_manager.models import ModuleCatalog

    name = ModuleCatalog.objects.filter(key=module_key).values_list("name", flat=True).first()
    return name or module_key.replace("_", " ").title()


# ---- users -------------------------------------------------------------

def invitation_accepted(invitation, user):
    notify(
        event_type="users.invitation_accepted", company=invitation.company,
        recipients=[invitation.invited_by], actor=user,
        title=f"{_name(user)} joined {invitation.company.name}",
        body="They accepted your invitation.",
        link="/users",
    )


def roles_changed(membership, *, actor, role_names):
    notify(
        event_type="users.roles_changed", company=membership.company,
        recipients=[membership.user], actor=actor,
        title="Your roles were changed",
        body=f"Your roles in {membership.company.name} are now: {', '.join(role_names) or 'none'}.",
        link="/profile",
    )

    # Open tabs reload permissions, so menus match the new roles at once.
    def push():
        try:
            push_permissions_changed(membership.user_id, membership.company_id)
        except Exception:
            logger.exception("Could not push permission change")

    transaction.on_commit(push)


def membership_status_changed(membership, *, actor):
    from apps.memberships.models import CompanyMembership

    company = membership.company
    if membership.status == CompanyMembership.Status.ACTIVE:
        title, body = f"Your access to {company.name} was restored", "You can sign in to this company again."
    elif membership.status == CompanyMembership.Status.SUSPENDED:
        title, body = f"Your access to {company.name} was suspended", "Contact your company administrator."
    else:
        title, body = f"You were removed from {company.name}", "Contact your company administrator."
    notify(
        event_type="users.membership_status", company=company,
        recipients=[membership.user], actor=actor,
        title=title, body=body, link="/dashboard",
    )


# ---- company -----------------------------------------------------------

def company_status_changed(company, *, actor):
    suspended = company.status == company.Status.SUSPENDED
    notify(
        event_type="company.status_changed", company=company,
        recipients=users_with_permission(company, "company.settings.update"), actor=actor,
        title=f"{company.name} was {'suspended' if suspended else 'reactivated'} by Pulse",
        body=(
            "Members cannot use this company until it is reactivated. Contact Pulse support."
            if suspended else "Members can use this company again."
        ),
        link="/company-details",
    )


def company_registered(company, *, actor):
    notify(
        event_type="platform.company_registered", company=None,
        recipients=platform_admin_users(), actor=actor,
        title=f"New company: {company.name}",
        body=f"{company.industry} · {company.city}, {company.country}",
        link=f"/platform-admin/companies/{company.pk}",
    )


# ---- modules -----------------------------------------------------------

def module_changed(company, module_key, change, *, actor):
    notify(
        event_type="modules.changed", company=company,
        recipients=users_with_permission(company, "modules.configure"), actor=actor,
        title=f"{_module_name(module_key)} was {change}",
        body=f"By {_name(actor)}." if actor else "",
        link="/modules",
    )


# ---- billing -----------------------------------------------------------

BILLING_MESSAGES = {
    # event type: (notification event, title template)
    "payment_success": ("billing.payment", "Payment received for {module}"),
    "renewal_success": ("billing.payment", "{module} subscription renewed"),
    "payment_failure": ("billing.problem", "Payment failed for {module}"),
    "expiry_7_days": ("billing.problem", "{module} subscription expires in 7 days"),
    "expiry_3_days": ("billing.problem", "{module} subscription expires in 3 days"),
    "expired": ("billing.problem", "{module} subscription expired"),
    "cancelled": ("billing.problem", "{module} subscription cancelled"),
}


def subscription_event(subscription_notification):
    """Deliver a recorded SubscriptionNotification to the company's billing
    managers (and failed payments to Platform Admins)."""
    subscription = subscription_notification.subscription
    company = subscription.company
    event_type, template = BILLING_MESSAGES[subscription_notification.event_type]
    title = template.format(module=subscription.module.name)
    key = f"billing:{subscription_notification.dedupe_key}"
    notify(
        event_type=event_type, company=company,
        recipients=users_with_permission(company, "billing.manage"),
        title=title, link="/billing", dedupe_key=key,
    )
    if subscription_notification.event_type == "payment_failure":
        notify(
            event_type="platform.payment_failed", company=None,
            recipients=platform_admin_users(),
            title=f"{company.name}: {title.lower()}",
            link="/platform-admin/billing", dedupe_key=f"platform:{key}",
        )


def webhook_failed(event):
    notify(
        event_type="platform.webhook_failed", company=None,
        recipients=platform_admin_users(),
        title=f"Payment webhook failed: {event.event_type}",
        body=event.error,
        link="/platform-admin/billing",
        dedupe_key=f"webhook:{event.event_id}",
    )
