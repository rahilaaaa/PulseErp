from celery import shared_task


@shared_task(name="apps.notifications.tasks.dispatch_email_outbox")
def dispatch_email_outbox():
    """Send queued notification emails. Safe to run from several workers at once."""
    from .email_outbox import dispatch

    return dispatch()
