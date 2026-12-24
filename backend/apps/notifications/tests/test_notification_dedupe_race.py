import threading
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from django.db import IntegrityError, connections, transaction
from django.test import TransactionTestCase

from ..models import EmailOutbox, Notification, NotificationPreference
from ..services import _is_dedupe_conflict, notify
from .test_notifications import make_company, make_member, make_user


EVENT = "modules.changed"
WAIT_SECONDS = 10


def _gated_save(barrier, original_save):
    """Save function whose first call on each worker thread waits at barrier.

    Every worker has already run its existence pre-check when the barrier
    opens, so the inserts race on the database constraint rather than on
    the pre-check.
    """
    def save(instance, *args, **kwargs):
        thread = threading.current_thread()
        if not getattr(thread, "pulse_gate_passed", False):
            thread.pulse_gate_passed = True
            barrier.wait()
        return original_save(instance, *args, **kwargs)
    return save


def _worker(fn):
    try:
        return fn()
    finally:
        connections.close_all()


def run_workers(*callables, gate=True):
    """Run callables on separate threads, each with its own DB connection.

    With gate=True, all workers must reach their first insert before any
    insert proceeds. Every wait is bounded, so a stuck test fails quickly.
    """
    original_save = Notification.save
    patches = []
    if gate:
        barrier = threading.Barrier(len(callables), timeout=WAIT_SECONDS)
        patches.append(mock.patch.object(
            Notification, "save", _gated_save(barrier, original_save),
        ))
    for patch in patches:
        patch.start()
    try:
        with ThreadPoolExecutor(max_workers=len(callables)) as pool:
            futures = [pool.submit(_worker, fn) for fn in callables]
            return [future.result(timeout=WAIT_SECONDS * 3) for future in futures]
    finally:
        for patch in patches:
            patch.stop()


class NotificationDedupeTestCase(TransactionTestCase):
    def setUp(self):
        self.company = make_company("Acme")
        self.alice = make_user("alice@example.com")
        self.bob = make_user("bob@example.com")
        self.carol = make_user("carol@example.com")
        for user in (self.alice, self.bob, self.carol):
            make_member(user, self.company)
        # Email on, so email dispatch is observable.
        for user in (self.alice, self.bob):
            NotificationPreference.objects.create(user=user, event_type=EVENT, email=True)

        push_patch = mock.patch("apps.notifications.realtime.push_created")
        email_patch = mock.patch("apps.notifications.email_outbox.kick")
        self.push = push_patch.start()
        self.email = email_patch.start()
        self.addCleanup(push_patch.stop)
        self.addCleanup(email_patch.stop)

    def notify(self, recipients, dedupe_key="evt-1", **extra):
        return notify(
            event_type=EVENT, company=self.company, recipients=recipients,
            title="Hello", dedupe_key=dedupe_key, **extra,
        )

    def pushed_recipients(self):
        return sorted(
            n.recipient.email for call in self.push.call_args_list for n in call.args[0]
        )

    def emailed_user_ids(self):
        # Queued in the outbox; kick is mocked, so rows stay pending for inspection.
        return sorted(EmailOutbox.objects.values_list("recipient_id", flat=True))


class ConcurrentDedupeTests(NotificationDedupeTestCase):
    def test_same_key_race_creates_one_row_and_one_delivery(self):
        with mock.patch(
            "apps.notifications.services._is_dedupe_conflict", wraps=_is_dedupe_conflict,
        ) as conflict:
            results = run_workers(
                lambda: self.notify([self.alice]),
                lambda: self.notify([self.alice]),
            )

        # Only the exception path calls the check, and a non-duplicate would
        # have re-raised. So one call proves one insert lost the race.
        self.assertEqual(conflict.call_count, 1)
        self.assertEqual(sorted(len(r) for r in results), [0, 1])
        self.assertEqual(Notification.objects.filter(recipient=self.alice).count(), 1)
        self.assertEqual(self.pushed_recipients(), ["alice@example.com"])
        self.assertEqual(self.emailed_user_ids(), [self.alice.pk])

    def test_mixed_batch_race_keeps_valid_recipients(self):
        # Thread A is racing on alice (a duplicate) while also creating bob.
        results = run_workers(
            lambda: self.notify([self.alice, self.bob]),
            lambda: self.notify([self.alice]),
        )

        self.assertEqual(Notification.objects.filter(recipient=self.alice).count(), 1)
        self.assertEqual(Notification.objects.filter(recipient=self.bob).count(), 1)
        self.assertEqual(sum(len(r) for r in results), 2)
        self.assertEqual(self.pushed_recipients(), ["alice@example.com", "bob@example.com"])
        self.assertEqual(self.emailed_user_ids(), sorted([self.alice.pk, self.bob.pk]))

    def test_race_inside_outer_transaction_keeps_it_usable(self):
        def racing_request():
            with transaction.atomic():
                created = self.notify([self.alice, self.bob])
                # A write after the conflict must still commit.
                NotificationPreference.objects.create(
                    user=self.carol, event_type=EVENT, email=False,
                )
                return created

        results = run_workers(racing_request, lambda: self.notify([self.alice]))

        self.assertTrue(NotificationPreference.objects.filter(user=self.carol).exists())
        self.assertEqual(Notification.objects.filter(recipient=self.alice).count(), 1)
        self.assertEqual(Notification.objects.filter(recipient=self.bob).count(), 1)
        self.assertEqual(self.emailed_user_ids(), sorted([self.alice.pk, self.bob.pk]))
        self.assertEqual(sum(len(r) for r in results), 2)

    def test_distinct_recipients_with_same_event_key_do_not_collide(self):
        # Keys are per recipient, so one event key can reach several people.
        results = run_workers(
            lambda: self.notify([self.alice]),
            lambda: self.notify([self.bob]),
        )

        self.assertEqual([len(r) for r in results], [1, 1])
        self.assertEqual(Notification.objects.count(), 2)


class SequentialDedupeTests(NotificationDedupeTestCase):
    def test_duplicate_call_creates_and_delivers_nothing(self):
        self.notify([self.alice])
        self.assertEqual(self.notify([self.alice]), [])

        self.assertEqual(Notification.objects.count(), 1)
        self.assertEqual(self.push.call_count, 1)
        self.assertEqual(EmailOutbox.objects.count(), 1)

    def test_retry_with_new_recipient_creates_only_the_new_one(self):
        self.notify([self.alice])
        created = self.notify([self.alice, self.bob])

        self.assertEqual([n.recipient for n in created], [self.bob])
        self.assertEqual(Notification.objects.count(), 2)
        self.assertEqual(self.emailed_user_ids(), sorted([self.alice.pk, self.bob.pk]))

    def test_null_and_empty_keys_never_conflict(self):
        for key in (None, ""):
            self.notify([self.alice, self.bob], dedupe_key=key)
            self.notify([self.alice, self.bob], dedupe_key=key)

        self.assertEqual(Notification.objects.count(), 8)
        self.assertFalse(Notification.objects.filter(dedupe_key__isnull=False).exists())

    def test_mixed_keyed_and_unkeyed_in_one_call(self):
        self.notify([self.alice], dedupe_key="evt-2")
        created = self.notify([self.alice, self.bob], dedupe_key=None)

        self.assertEqual(sorted(n.recipient_id for n in created), sorted([self.alice.pk, self.bob.pk]))
        self.assertEqual(Notification.objects.filter(dedupe_key="evt-2:%d" % self.alice.pk).count(), 1)

    def test_rollback_after_keyed_insert_leaves_nothing(self):
        with self.assertRaisesMessage(RuntimeError, "rollback"):
            with transaction.atomic():
                self.notify([self.alice, self.bob])
                raise RuntimeError("rollback")

        self.assertFalse(Notification.objects.exists())
        self.assertEqual(self.push.call_count, 0)
        self.assertEqual(EmailOutbox.objects.count(), 0)

    def test_unexpected_integrity_error_is_not_swallowed(self):
        other_violation = IntegrityError("null value violates not-null constraint")
        other_violation.__cause__ = _FakeDatabaseError(sqlstate="23502", constraint_name="notifications_title_not_null")

        with mock.patch.object(Notification, "save", side_effect=other_violation):
            with self.assertRaises(IntegrityError):
                self.notify([self.alice])

        self.assertFalse(Notification.objects.exists())
        self.assertEqual(self.push.call_count, 0)
        self.assertEqual(EmailOutbox.objects.count(), 0)

    def test_only_the_dedupe_constraint_counts_as_a_duplicate(self):
        dedupe = IntegrityError("duplicate")
        dedupe.__cause__ = _FakeDatabaseError(sqlstate="23505", constraint_name="notifications_dedupe_key_key")
        other_unique = IntegrityError("duplicate")
        other_unique.__cause__ = _FakeDatabaseError(sqlstate="23505", constraint_name="other_unique")
        no_cause = IntegrityError("duplicate")

        self.assertTrue(_is_dedupe_conflict(dedupe))
        self.assertFalse(_is_dedupe_conflict(other_unique))
        self.assertFalse(_is_dedupe_conflict(no_cause))


class _FakeDatabaseError(Exception):
    """Stands in for a psycopg error: sqlstate plus diag.constraint_name."""

    def __init__(self, sqlstate, constraint_name):
        super().__init__(constraint_name)
        self.sqlstate = sqlstate
        self.diag = mock.Mock(constraint_name=constraint_name)
