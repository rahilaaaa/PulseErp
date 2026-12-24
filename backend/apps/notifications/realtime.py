from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.core import signing

from .serializers import NotificationSerializer


TICKET_SALT = "notifications.ws-ticket"
TICKET_MAX_AGE_SECONDS = 30


def group_name(user_id, company_id):
    scope = f"c{company_id}" if company_id is not None else "platform"
    return f"notif.u{user_id}.{scope}"


def make_ticket(user_id, company_id):
    """A short-lived signed ticket. Browsers cannot send an Authorization
    header on a WebSocket, and a JWT in the URL could end up in logs."""
    return signing.dumps({"u": user_id, "c": company_id}, salt=TICKET_SALT)


def read_ticket(ticket):
    """Return (user_id, company_id) or raise signing.BadSignature."""
    data = signing.loads(ticket, salt=TICKET_SALT, max_age=TICKET_MAX_AGE_SECONDS)
    return data["u"], data["c"]


def _send(group, message):
    layer = get_channel_layer()
    if layer is not None:
        async_to_sync(layer.group_send)(group, message)


def push_created(notifications):
    for notification in notifications:
        _send(
            group_name(notification.recipient_id, notification.company_id),
            {"type": "notification.created", "notification": NotificationSerializer(notification).data},
        )


def push_feed_changed(user_id, company_id):
    """Read state changed (for example in another tab); clients reload."""
    _send(group_name(user_id, company_id), {"type": "feed.changed"})


def push_permissions_changed(user_id, company_id):
    """The user's roles changed; the client reloads its permissions."""
    _send(group_name(user_id, company_id), {"type": "permissions.changed"})
