import logging

from django.db import transaction

from apps.notifications.services import notify


logger = logging.getLogger(__name__)


def notify_after_commit(*, event_type, recipients, company, title, body, link, actor=None, dedupe_key=None):
    """Queue an in-app notification (and any opted-in email) for after commit.

    Delivery is skipped entirely if the surrounding transaction rolls back.
    Failures are logged without the notification body, so a broken delivery
    cannot undo a committed review or assignment.
    """
    users = [user for user in recipients if user is not None]
    if not users:
        return

    def deliver():
        try:
            notify(
                event_type=event_type,
                recipients=users,
                title=title,
                company=company,
                body=body,
                link=link,
                actor=actor,
                dedupe_key=dedupe_key,
            )
        except Exception:
            logger.exception("Could not deliver Project Management notification %s", event_type)

    transaction.on_commit(deliver)
