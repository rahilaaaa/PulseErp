"""Durable email outbox for notification emails.

notify() queues one row per email recipient in the caller's transaction, so an
email exists if and only if the event committed. A dispatcher then:

1. Claims due rows in a short transaction, using SELECT ... FOR UPDATE SKIP LOCKED.
   Each claim gets a token and a lease.
2. Sends outside any database transaction or row lock, so a slow SMTP server
   holds no locks.
3. Records the outcome only if the claim token still matches. A worker whose
   lease expired cannot overwrite a row another worker reclaimed.

Delivery is at least once at the SMTP boundary. If the mail server accepts a
message and the worker stops before recording it as sent, the lease expires
and the message is sent again. Exactly-once SMTP delivery is not guaranteed.

Retries back off exponentially up to a cap. After the configured attempts, the
row is marked failed and its content is blanked.
"""

import logging
import uuid
from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils import timezone

from .models import EmailOutbox

logger = logging.getLogger(__name__)

PENDING = EmailOutbox.Status.PENDING
PROCESSING = EmailOutbox.Status.PROCESSING
SENT = EmailOutbox.Status.SENT
FAILED = EmailOutbox.Status.FAILED

RETENTION_DAYS = 30


def queue(*, recipient_ids, event_type, company, title, body, link, dedupe_key):
    """Queue one email per recipient. Runs in the caller's transaction.

    A repeated dedupe key for a recipient is ignored by the unique constraint, so a
    repeated event queues one email even when no in-app row exists for that user.
    """
    if not recipient_ids:
        return 0
    rows = [
        EmailOutbox(
            recipient_id=user_id, company=company, event_type=event_type,
            title=title[:200], body=body, link=link,
            dedupe_key=f"email:{dedupe_key}:{user_id}" if dedupe_key else None,
        )
        for user_id in recipient_ids
    ]
    EmailOutbox.objects.bulk_create(rows, ignore_conflicts=True)
    return len(rows)


def kick():
    """Ask for a dispatch soon. Failure is harmless: the beat schedule picks the rows up."""
    from .tasks import dispatch_email_outbox

    try:
        dispatch_email_outbox.delay()
    except Exception:
        logger.exception("Could not queue email dispatch; the scheduled dispatcher will send it")


def _backoff(attempts):
    base = settings.NOTIFICATION_EMAIL_RETRY_BASE_SECONDS
    cap = settings.NOTIFICATION_EMAIL_RETRY_MAX_SECONDS
    return min(cap, base * (2 ** max(0, attempts - 1)))


def claim_due(now=None, limit=None):
    """Claim due rows in one short transaction. Returns the rows this worker must send."""
    now = now or timezone.now()
    limit = limit or settings.NOTIFICATION_EMAIL_BATCH_SIZE
    lease = timedelta(seconds=settings.NOTIFICATION_EMAIL_LEASE_SECONDS)
    max_attempts = settings.NOTIFICATION_EMAIL_MAX_ATTEMPTS
    claimed = []
    exhausted = []
    with transaction.atomic():
        rows = list(
            EmailOutbox.objects.select_for_update(skip_locked=True)
            .filter(
                Q(status=PENDING, next_attempt_at__lte=now)
                # A lease that expired means the worker stopped. Recover the row,
                # unless its attempts are used up, in which case it fails closed.
                | Q(status=PROCESSING, lease_expires_at__lt=now)
            )
            .order_by("next_attempt_at", "pk")[:limit]
        )
        for row in rows:
            if row.attempts >= max_attempts:
                row.status = FAILED
                row.last_error = "Delivery attempts were exhausted."
                row.title, row.body, row.link = "", "", ""
                row.claim_token, row.lease_expires_at = "", None
                exhausted.append(row)
                continue
            row.status = PROCESSING
            row.attempts += 1
            row.claim_token = uuid.uuid4().hex
            row.lease_expires_at = now + lease
            claimed.append(row)
        if claimed or exhausted:
            EmailOutbox.objects.bulk_update(
                claimed + exhausted,
                ["status", "attempts", "claim_token", "lease_expires_at", "last_error", "title", "body", "link"],
            )
    return claimed


def _record(row, values):
    """Write an outcome only if this worker still holds the claim."""
    return EmailOutbox.objects.filter(pk=row.pk, status=PROCESSING, claim_token=row.claim_token).update(**values)


def _mark_sent(row):
    _record(row, {
        "status": SENT, "sent_at": timezone.now(), "last_error": "",
        "title": "", "body": "", "link": "", "claim_token": "", "lease_expires_at": None,
    })


def _mark_failed(row, reason):
    _record(row, {
        "status": FAILED, "last_error": reason[:200],
        "title": "", "body": "", "link": "", "claim_token": "", "lease_expires_at": None,
    })


def _retry_or_fail(row, reason):
    if row.attempts >= settings.NOTIFICATION_EMAIL_MAX_ATTEMPTS:
        _mark_failed(row, reason)
        return "failed"
    _record(row, {
        "status": PENDING,
        "next_attempt_at": timezone.now() + timedelta(seconds=_backoff(row.attempts)),
        "last_error": reason[:200], "claim_token": "", "lease_expires_at": None,
    })
    return "retried"


def send_message(user, title, body, link):
    """Render and send one notification email. Raises on SMTP failure."""
    context = {
        "recipient_name": user.first_name or user.email,
        "title": title,
        "body": body,
        "action_url": f"{settings.FRONTEND_URL}{link}" if link else settings.FRONTEND_URL,
        "preferences_url": f"{settings.FRONTEND_URL}/settings/notifications",
    }
    message = EmailMultiAlternatives(
        subject=title,
        body=render_to_string("emails/notification.txt", context),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[user.email],
    )
    message.attach_alternative(render_to_string("emails/notification.html", context), "text/html")
    message.send()


# Events whose recipients are chosen by a permission. Their email is queued in one transaction and
# sent later, so eligibility is checked again at delivery. Other events are unchanged.
DELIVERY_CHECKED_EVENTS = frozenset({"company.status_changed", "billing.payment", "billing.problem"})


def _recipient_still_eligible(row, user):
    """True if the recipient still holds the event's permission in the event's company, with an active membership."""
    if row.event_type not in DELIVERY_CHECKED_EVENTS or row.company_id is None:
        return True

    from apps.authorization.access import get_company_permissions
    from apps.memberships.models import CompanyMembership

    from .events import EVENTS

    membership_is_active = CompanyMembership.objects.filter(
        company_id=row.company_id,
        user=user,
        status=CompanyMembership.Status.ACTIVE,
    ).exists()
    if not membership_is_active:
        return False

    permission = EVENTS[row.event_type].permission
    return permission in get_company_permissions(user=user, company=row.company)


def deliver(row):
    """Send one claimed row and record the outcome. Never called inside a transaction."""
    user = get_user_model().objects.filter(pk=row.recipient_id, is_active=True).first()
    if user is None or not user.email:
        _mark_failed(row, "The recipient is unavailable or has no email address.")
        return "failed"
    if not _recipient_still_eligible(row, user):
        _mark_failed(row, "The recipient is no longer eligible for this notification.")
        return "failed"
    try:
        send_message(user, row.title, row.body, row.link)
    except (SMTPException, OSError) as exc:
        return _retry_or_fail(row, f"Email delivery failed: {exc.__class__.__name__}")
    except Exception:
        logger.exception("Unexpected error sending notification email %s", row.pk)
        return _retry_or_fail(row, "Email delivery failed unexpectedly.")
    _mark_sent(row)
    return "sent"


def purge_finished(now=None):
    """Delete finished rows past the retention period. Their content is already blank."""
    now = now or timezone.now()
    cutoff = now - timedelta(days=RETENTION_DAYS)
    ids = list(
        EmailOutbox.objects.filter(status__in=[SENT, FAILED], created_at__lt=cutoff)
        .values_list("pk", flat=True)[:1000]
    )
    if ids:
        EmailOutbox.objects.filter(pk__in=ids).delete()
    return len(ids)


def dispatch(now=None):
    """Claim, send and record one batch. Returns a summary."""
    summary = {"claimed": 0, "sent": 0, "retried": 0, "failed": 0, "purged": 0}
    for row in claim_due(now):
        summary["claimed"] += 1
        outcome = deliver(row)
        if outcome == "retried":
            summary["retried"] += 1
        elif outcome == "failed":
            summary["failed"] += 1
        else:
            summary["sent"] += 1
    summary["purged"] = purge_finished(now)
    return summary
