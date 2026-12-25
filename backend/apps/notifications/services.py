import logging

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.memberships.models import CompanyMembership

from . import email_outbox
from .events import EVENTS, EVENT_MODULE_LABELS
from .models import Notification, NotificationPreference


logger = logging.getLogger(__name__)

PLATFORM_ADMIN_GROUP = "Platform Admin"
UNIQUE_VIOLATION = "23505"


# ---- recipients --------------------------------------------------------

def users_with_permission(company, codename):
    """Active members of the company who hold a permission.

    Owners hold every active permission, as in apps.authorization.access.
    """
    User = get_user_model()
    active = Q(
        company_memberships__company=company,
        company_memberships__status=CompanyMembership.Status.ACTIVE,
    )
    is_owner = Q(company_memberships__role=CompanyMembership.Role.OWNER)
    has_role_permission = Q(
        company_memberships__role_assignments__role__company=company,
        company_memberships__role_assignments__role__role_permissions__permission__codename=codename,
        company_memberships__role_assignments__role__role_permissions__permission__is_active=True,
    )
    return list(
        User.objects.filter(is_active=True)
        .filter(active & (is_owner | has_role_permission))
        .distinct()
    )


def platform_admin_users():
    User = get_user_model()
    return list(
        User.objects.filter(is_active=True)
        .filter(Q(is_superuser=True) | Q(groups__name=PLATFORM_ADMIN_GROUP))
        .distinct()
    )


# ---- preferences -------------------------------------------------------

def preferences_for(user_ids, event_type):
    """Return {user_id: (in_app, email)} with defaults filled in."""
    event = EVENTS[event_type]
    saved = {
        pref.user_id: pref
        for pref in NotificationPreference.objects.filter(
            user_id__in=user_ids, event_type=event_type,
        )
    }
    result = {}
    for user_id in user_ids:
        pref = saved.get(user_id)
        in_app = True if event.mandatory or pref is None else pref.in_app
        email = event.email if pref is None else pref.email
        result[user_id] = (in_app, email)
    return result


def wants_email(user, event_type):
    return preferences_for([user.pk], event_type)[user.pk][1]


def preference_items(user, keys):
    saved = {
        pref.event_type: pref
        for pref in NotificationPreference.objects.filter(user=user, event_type__in=keys)
    }
    items = []
    for key in keys:
        event = EVENTS[key]
        pref = saved.get(key)
        items.append({
            "event_type": key,
            "label": event.label,
            "description": event.description,
            "module": event.module,
            "module_label": EVENT_MODULE_LABELS[event.module],
            "mandatory": event.mandatory,
            "in_app": True if event.mandatory or pref is None else pref.in_app,
            "email": event.email if pref is None else pref.email,
        })
    return items


@transaction.atomic
def save_preferences(user, items):
    for item in items:
        event = EVENTS[item["event_type"]]
        NotificationPreference.objects.update_or_create(
            user=user,
            event_type=item["event_type"],
            defaults={
                "in_app": True if event.mandatory else item["in_app"],
                "email": item["email"],
            },
        )


# ---- sending -----------------------------------------------------------

def notify(
    *,
    event_type,
    recipients,
    title,
    company=None,
    body="",
    link="",
    actor=None,
    dedupe_key=None,
    send_email=True,
):
    """Notify each recipient once, following their preferences.

    company is required for company events and must be None for platform
    events, so a feed can never mix the two.
    send_email=False is for callers that send their own email (HRMS leave).
    """
    event = EVENTS[event_type]
    if event.platform != (company is None):
        raise ValueError(f"{event_type}: company does not match the event scope.")

    users = {}
    for user in recipients:
        if user is None or not user.is_active:
            continue
        if actor is not None and user.pk == actor.pk:
            continue
        users[user.pk] = user
    if not users:
        return []

    prefs = preferences_for(list(users), event_type)

    # In-app rows only for people who can open this feed: active members of
    # the company, or Platform Admins for platform events. Email still
    # reaches others (for example a member told their access was suspended).
    if company is not None:
        feed_users = set(
            CompanyMembership.objects.filter(
                company=company, status=CompanyMembership.Status.ACTIVE, user_id__in=users,
            ).values_list("user_id", flat=True)
        )
    else:
        feed_users = {user.pk for user in platform_admin_users() if user.pk in users}

    keys = {}
    if dedupe_key:
        keys = {user_id: f"{dedupe_key}:{user_id}" for user_id in users}
        already = set(
            Notification.objects.filter(dedupe_key__in=keys.values())
            .values_list("recipient_id", flat=True)
        )
        users = {pk: user for pk, user in users.items() if pk not in already}

    rows = [
        Notification(
            company=company,
            recipient=user,
            actor=actor,
            event_type=event_type,
            module_key=event.module,
            title=title[:200],
            body=body,
            link=link,
            dedupe_key=keys.get(user_id),
        )
        for user_id, user in users.items()
        if prefs[user_id][0] and user_id in feed_users
    ]
    # Rows without a key cannot conflict, so they go in one statement.
    created = Notification.objects.bulk_create([row for row in rows if row.dedupe_key is None])
    keyed_rows = [row for row in rows if row.dedupe_key is not None]
    created_keyed, duplicate_user_ids = _insert_keyed(keyed_rows)
    created.extend(created_keyed)

    email_user_ids = [
        user_id for user_id in users
        if send_email and prefs[user_id][1] and user_id not in duplicate_user_ids
    ]
    # The email is queued in this transaction: it exists only if the event commits.
    queued = email_outbox.queue(
        recipient_ids=email_user_ids, event_type=event_type, company=company,
        title=title, body=body, link=link, dedupe_key=dedupe_key,
    )
    _after_commit(created, bool(queued))
    return created


# Default name PostgreSQL gives the UNIQUE constraint on Notification.dedupe_key.
DEDUPE_CONSTRAINT = "notifications_dedupe_key_key"


def _insert_keyed(rows):
    """Insert rows with a dedupe key, one savepoint each.

    A concurrent request can insert the same key after our pre-check. That
    conflict is skipped for this row only, so the other recipients and the
    surrounding transaction are unaffected. Any other IntegrityError is
    re-raised. Returns (created rows, recipient ids that were duplicates).
    """
    created = []
    duplicates = set()
    for row in rows:
        try:
            with transaction.atomic():
                row.save(force_insert=True)
        except IntegrityError as exc:
            if not _is_dedupe_conflict(exc):
                raise
            duplicates.add(row.recipient_id)
            continue
        created.append(row)
    return created, duplicates


def _is_dedupe_conflict(exc):
    cause = exc.__cause__
    diag = getattr(cause, "diag", None)
    return (
        getattr(cause, "sqlstate", None) == UNIQUE_VIOLATION
        and getattr(diag, "constraint_name", None) == DEDUPE_CONSTRAINT
    )


def _after_commit(created, email_queued):
    """Push and kick the email dispatcher once the caller's transaction has committed.

    The business change and the queued email are already saved. A Redis or broker
    outage is logged and does not fail the request. Polling and the scheduled
    dispatcher recover the rows.
    """
    from .realtime import push_created

    def deliver():
        if created:
            try:
                push_created(created)
            except Exception:
                logger.exception("Could not push notifications in real time")
        if email_queued:
            email_outbox.kick()

    transaction.on_commit(deliver)


# ---- reading -----------------------------------------------------------

def unread_count(feed):
    return feed.filter(is_read=False).count()


def mark_read(feed, notification_id, *, read=True):
    notification = feed.get(pk=notification_id)
    if notification.is_read != read:
        notification.is_read = read
        notification.read_at = timezone.now() if read else None
        notification.save(update_fields=["is_read", "read_at"])
    return notification


def mark_all_read(feed, *, up_to_id=None):
    """Mark the feed read. up_to_id leaves alone anything newer that arrived
    after the user opened the dropdown."""
    unread = feed.filter(is_read=False)
    if up_to_id is not None:
        unread = unread.filter(pk__lte=up_to_id)
    return unread.update(is_read=True, read_at=timezone.now())
