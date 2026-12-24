"""Durable email outbox: queueing, claims, retries, recovery and deduplication.

Sending is mocked at send_message, so no SMTP connection is made. Concurrency
tests use TransactionTestCase with independent database connections.
"""

import threading
from datetime import timedelta
from smtplib import SMTPException
from unittest import mock

from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from .. import email_outbox
from ..email_outbox import kick as real_kick
from ..models import EmailOutbox, Notification, NotificationPreference
from ..services import notify
from .test_notifications import make_company, make_member, make_user

EVENT = "modules.changed"
MANDATORY_EVENT = "users.roles_changed"
Status = EmailOutbox.Status


class OutboxBase(TestCase):
    def setUp(self):
        self.company = make_company("Outbox Co")
        self.alice = make_user("outbox-alice@example.com")
        self.bob = make_user("outbox-bob@example.com")
        self.carol = make_user("outbox-carol@example.com")
        for user in (self.alice, self.bob, self.carol):
            make_member(user, self.company)
        self.kick = self.patch("kick", "apps.notifications.email_outbox.kick")

    def patch(self, name, target):
        patcher = mock.patch(target)
        started = patcher.start()
        self.addCleanup(patcher.stop)
        return started

    def email_on(self, user, event_type=EVENT, in_app=True):
        NotificationPreference.objects.create(user=user, event_type=event_type, email=True, in_app=in_app)

    def send(self, recipients, *, event_type=EVENT, dedupe_key=None, **extra):
        with self.captureOnCommitCallbacks(execute=True):
            return notify(
                event_type=event_type, company=self.company, recipients=recipients,
                title="Heads up", body="Details here", link="/x", dedupe_key=dedupe_key, **extra,
            )

    def queued_for(self, user):
        return EmailOutbox.objects.filter(recipient=user)


class QueueingMatrixTests(OutboxBase):
    def test_in_app_only_recipient_gets_no_email(self):
        self.send([self.alice])
        self.assertFalse(self.queued_for(self.alice).exists())
        self.assertEqual(Notification.objects.filter(recipient=self.alice).count(), 1)

    def test_both_channels_enabled_gets_a_notification_and_an_email(self):
        self.email_on(self.alice)
        self.send([self.alice])
        self.assertEqual(Notification.objects.filter(recipient=self.alice).count(), 1)
        queued = self.queued_for(self.alice).get()
        self.assertEqual((queued.status, queued.title, queued.link), (Status.PENDING, "Heads up", "/x"))

    def test_email_only_recipient_is_queued_without_an_in_app_row(self):
        self.email_on(self.bob, in_app=False)
        self.send([self.bob])
        self.assertFalse(Notification.objects.filter(recipient=self.bob).exists())
        self.assertEqual(self.queued_for(self.bob).count(), 1)

    def test_both_channels_disabled_queues_nothing(self):
        NotificationPreference.objects.create(user=self.carol, event_type=EVENT, email=False, in_app=False)
        self.send([self.carol])
        self.assertFalse(Notification.objects.filter(recipient=self.carol).exists())
        self.assertFalse(self.queued_for(self.carol).exists())

    def test_mandatory_event_keeps_in_app_and_still_follows_email_preference(self):
        NotificationPreference.objects.create(user=self.alice, event_type=MANDATORY_EVENT, in_app=False, email=False)
        self.send([self.alice], event_type=MANDATORY_EVENT)
        self.assertEqual(Notification.objects.filter(recipient=self.alice).count(), 1)
        self.assertFalse(self.queued_for(self.alice).exists())

    def test_send_email_false_queues_nothing(self):
        self.email_on(self.alice)
        self.send([self.alice], send_email=False)
        self.assertFalse(EmailOutbox.objects.exists())

    def test_inactive_recipient_is_not_queued(self):
        self.email_on(self.alice)
        self.alice.is_active = False
        self.alice.save(update_fields=["is_active"])
        self.send([self.alice])
        self.assertFalse(EmailOutbox.objects.exists())


class DuplicateAndRollbackTests(OutboxBase):
    def test_repeated_keyed_event_queues_one_email_for_an_email_only_recipient(self):
        # No Notification row exists for an email-only user, so the feed cannot
        # deduplicate them. The outbox key must.
        self.email_on(self.bob, in_app=False)
        self.send([self.bob], dedupe_key="evt-42")
        self.send([self.bob], dedupe_key="evt-42")
        self.send([self.bob], dedupe_key="evt-42")
        self.assertEqual(self.queued_for(self.bob).count(), 1)

    def test_distinct_events_each_queue_their_own_email(self):
        self.email_on(self.bob, in_app=False)
        self.send([self.bob], dedupe_key="evt-1")
        self.send([self.bob], dedupe_key="evt-2")
        self.assertEqual(self.queued_for(self.bob).count(), 2)

    def test_unkeyed_events_are_not_deduplicated(self):
        self.email_on(self.bob, in_app=False)
        self.send([self.bob])
        self.send([self.bob])
        self.assertEqual(self.queued_for(self.bob).count(), 2)

    def test_rollback_removes_the_queued_email_with_the_event(self):
        self.email_on(self.alice)
        with self.assertRaisesMessage(RuntimeError, "roll back"):
            with transaction.atomic():
                notify(event_type=EVENT, company=self.company, recipients=[self.alice], title="Gone")
                raise RuntimeError("roll back")
        self.assertFalse(EmailOutbox.objects.exists())
        self.assertFalse(Notification.objects.exists())

    def test_kick_is_sent_only_after_commit(self):
        self.email_on(self.alice)
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            with transaction.atomic():
                notify(event_type=EVENT, company=self.company, recipients=[self.alice], title="Later")
                self.kick.assert_not_called()
        self.assertEqual(len(callbacks), 1)
        callbacks[0]()
        self.kick.assert_called_once_with()

    def test_failed_kick_does_not_lose_the_queued_row(self):
        self.email_on(self.alice)
        self.send([self.alice])  # the mocked kick keeps the row pending
        row = self.queued_for(self.alice).get()
        with mock.patch("apps.notifications.tasks.dispatch_email_outbox.delay", side_effect=OSError("broker down")):
            with self.assertLogs("apps.notifications.email_outbox", level="ERROR"):
                real_kick()  # the unpatched function, as notify() would run it after commit
        self.assertEqual(self.queued_for(self.alice).get().pk, row.pk)
        self.assertEqual(self.queued_for(self.alice).get().status, Status.PENDING)


class DispatchTests(OutboxBase):
    def setUp(self):
        super().setUp()
        self.email_on(self.alice)
        self.send([self.alice])
        self.row = self.queued_for(self.alice).get()

    def test_successful_send_marks_sent_and_blanks_content(self):
        with mock.patch.object(email_outbox, "send_message") as send:
            summary = email_outbox.dispatch()
        send.assert_called_once()
        self.assertEqual(summary["sent"], 1)
        row = EmailOutbox.objects.get(pk=self.row.pk)
        self.assertEqual(row.status, Status.SENT)
        self.assertIsNotNone(row.sent_at)
        self.assertEqual((row.title, row.body, row.link, row.claim_token), ("", "", "", ""))

    def test_smtp_failure_retries_with_backoff_and_then_sends(self):
        with mock.patch.object(email_outbox, "send_message", side_effect=SMTPException("421 try later")):
            summary = email_outbox.dispatch()
        self.assertEqual(summary["retried"], 1)
        row = EmailOutbox.objects.get(pk=self.row.pk)
        self.assertEqual((row.status, row.attempts), (Status.PENDING, 1))
        self.assertGreater(row.next_attempt_at, timezone.now())
        self.assertIn("SMTPException", row.last_error)
        self.assertEqual(row.body, "Details here")  # kept until delivery

        with mock.patch.object(email_outbox, "send_message") as send:
            email_outbox.dispatch(now=row.next_attempt_at + timedelta(seconds=1))
        send.assert_called_once()
        self.assertEqual(EmailOutbox.objects.get(pk=self.row.pk).status, Status.SENT)

    @override_settings(NOTIFICATION_EMAIL_MAX_ATTEMPTS=2)
    def test_retry_exhaustion_fails_permanently_and_blanks_content(self):
        with mock.patch.object(email_outbox, "send_message", side_effect=OSError("connection reset")):
            email_outbox.dispatch()
            row = EmailOutbox.objects.get(pk=self.row.pk)
            email_outbox.dispatch(now=row.next_attempt_at + timedelta(seconds=1))
        row = EmailOutbox.objects.get(pk=self.row.pk)
        self.assertEqual((row.status, row.attempts), (Status.FAILED, 2))
        self.assertEqual((row.title, row.body), ("", ""))
        self.assertIn("OSError", row.last_error)

    def test_inactive_recipient_fails_without_sending(self):
        self.alice.is_active = False
        self.alice.save(update_fields=["is_active"])
        with mock.patch.object(email_outbox, "send_message") as send:
            email_outbox.dispatch()
        send.assert_not_called()
        self.assertEqual(EmailOutbox.objects.get(pk=self.row.pk).status, Status.FAILED)

    def test_worker_interruption_is_recovered_after_the_lease_expires(self):
        # Simulate a worker that claimed the row and then stopped.
        claimed = email_outbox.claim_due()
        self.assertEqual(len(claimed), 1)
        self.assertEqual(email_outbox.claim_due(), [])  # not due again while leased
        EmailOutbox.objects.filter(pk=self.row.pk).update(
            lease_expires_at=timezone.now() - timedelta(seconds=1),
        )
        with mock.patch.object(email_outbox, "send_message") as send:
            summary = email_outbox.dispatch()
        send.assert_called_once()
        self.assertEqual(summary["sent"], 1)
        row = EmailOutbox.objects.get(pk=self.row.pk)
        self.assertEqual((row.status, row.attempts), (Status.SENT, 2))

    @override_settings(NOTIFICATION_EMAIL_MAX_ATTEMPTS=1)
    def test_stale_claim_with_no_attempts_left_fails_closed_without_sending(self):
        email_outbox.claim_due()
        EmailOutbox.objects.filter(pk=self.row.pk).update(lease_expires_at=timezone.now() - timedelta(seconds=1))
        with mock.patch.object(email_outbox, "send_message") as send:
            email_outbox.dispatch()
        send.assert_not_called()
        self.assertEqual(EmailOutbox.objects.get(pk=self.row.pk).status, Status.FAILED)

    def test_stale_worker_cannot_overwrite_a_reclaimed_row(self):
        stale = email_outbox.claim_due()[0]
        EmailOutbox.objects.filter(pk=self.row.pk).update(lease_expires_at=timezone.now() - timedelta(seconds=1))
        fresh = email_outbox.claim_due()[0]
        self.assertNotEqual(stale.claim_token, fresh.claim_token)

        email_outbox._mark_sent(stale)  # late outcome from the worker that lost its lease
        row = EmailOutbox.objects.get(pk=self.row.pk)
        self.assertEqual(row.status, Status.PROCESSING)
        self.assertEqual(row.claim_token, fresh.claim_token)

    def test_purge_removes_finished_rows_past_retention_only(self):
        old = timezone.now() - timedelta(days=email_outbox.RETENTION_DAYS + 1)
        EmailOutbox.objects.filter(pk=self.row.pk).update(status=Status.SENT, created_at=old)
        recent = EmailOutbox.objects.create(recipient=self.bob, event_type=EVENT, title="Recent", status=Status.SENT)
        pending = EmailOutbox.objects.create(recipient=self.carol, event_type=EVENT, title="Waiting")
        email_outbox.purge_finished()
        self.assertFalse(EmailOutbox.objects.filter(pk=self.row.pk).exists())
        self.assertTrue(EmailOutbox.objects.filter(pk=recent.pk).exists())
        self.assertTrue(EmailOutbox.objects.filter(pk=pending.pk).exists())


class ConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.company = make_company("Outbox Race Co")
        self.user = make_user("outbox-race@example.com")
        make_member(self.user, self.company)
        NotificationPreference.objects.create(user=self.user, event_type=EVENT, email=True, in_app=False)

    def test_concurrent_queueing_of_one_key_creates_one_row(self):
        barrier = threading.Barrier(2, timeout=15)
        errors = []

        def queue_once():
            try:
                barrier.wait()
                with transaction.atomic():
                    notify(
                        event_type=EVENT, company=self.company, recipients=[self.user],
                        title="Race", dedupe_key="race-1",
                    )
            except Exception as exc:  # surfaced below
                errors.append(exc)
            finally:
                connection.close()

        with mock.patch("apps.notifications.email_outbox.kick"):
            threads = [threading.Thread(target=queue_once) for _ in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(30)
        self.assertEqual(errors, [])
        self.assertEqual(EmailOutbox.objects.filter(recipient=self.user).count(), 1)

    def test_a_locked_row_is_skipped_by_a_concurrent_claim(self):
        locked = EmailOutbox.objects.create(recipient=self.user, event_type=EVENT, title="Locked")
        free = EmailOutbox.objects.create(recipient=self.user, event_type=EVENT, title="Free")
        holding = threading.Event()
        release = threading.Event()
        claimed_ids = []

        def hold_lock():
            with transaction.atomic():
                list(EmailOutbox.objects.select_for_update().filter(pk=locked.pk))
                holding.set()
                release.wait(15)
            connection.close()

        holder = threading.Thread(target=hold_lock)
        holder.start()
        self.assertTrue(holding.wait(15))
        try:
            claimed_ids = [row.pk for row in email_outbox.claim_due()]
        finally:
            release.set()
            holder.join(15)
        self.assertEqual(claimed_ids, [free.pk])
        self.assertEqual(EmailOutbox.objects.get(pk=locked.pk).status, Status.PENDING)
