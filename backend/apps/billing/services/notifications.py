from apps.billing.models import SubscriptionNotification


def record_subscription_notification(subscription, event_type, dedupe_key, payload=None):
    """Record a once-only lifecycle notification event for a dispatcher."""
    notification, created = SubscriptionNotification.objects.get_or_create(
        dedupe_key=dedupe_key,
        defaults={
            "subscription": subscription,
            "event_type": event_type,
            "payload": payload or {},
        },
    )
    if created:
        from apps.notifications import core_events

        core_events.subscription_event(notification)
    return notification
