from datetime import datetime, timezone as dt_timezone
from unittest import mock

from django.test import TestCase, TransactionTestCase, override_settings

from apps.memberships.models import CompanyMembership
from apps.notifications.models import EmailOutbox, Notification, NotificationPreference
from pulse_plugin_project_management.models import Project, Task, TaskDeadlineReminder
from pulse_plugin_project_management.services import reminders
from pulse_plugin_project_management.services.reminders import send_deadline_reminders

from .support import (
    add_member, disable_project_management, enable_project_management, grant, make_company,
    make_membership, make_project, make_task, make_user,
)
from .test_concurrency import HoldAt, Racer


# 06:00 on 20 Dec in Kolkata (+05:30) is still 20 Dec; 20:00 UTC on 20 Dec is 21 Dec in Kiritimati.
MORNING_IN_KOLKATA = datetime(2026, 12, 20, 0, 30, tzinfo=dt_timezone.utc)
TODAY = datetime(2026, 12, 20).date()
DUE_TOMORROW = datetime(2026, 12, 21).date()
DUE_IN_TWO_DAYS = datetime(2026, 12, 22).date()
YESTERDAY = datetime(2026, 12, 19).date()


class ReminderBase(TestCase):
    def setUp(self):
        self.company = make_company("Reminder Co")
        enable_project_management(self.company)
        self.manager_user = make_user("rem-manager@test.invalid")
        self.manager = make_membership(self.manager_user, self.company)
        grant(self.manager, "projects.manage_all", "tasks.view_all")
        self.assignee_user = make_user("rem-assignee@test.invalid")
        self.assignee = make_membership(self.assignee_user, self.company)
        self.project = make_project(self.company, self.manager, code="PRJ-REM")
        add_member(self.project, self.assignee, self.manager_user)

    def run_at(self, instant=MORNING_IN_KOLKATA):
        with self.captureOnCommitCallbacks(execute=True):
            return send_deadline_reminders(now=instant)

    def notifications(self, event_type=None):
        qs = Notification.objects.filter(recipient=self.assignee_user)
        if event_type:
            qs = qs.filter(event_type=event_type)
        return qs


@override_settings(PROJECT_MANAGEMENT_DEADLINE_REMINDER_LEAD_DAYS=1)
class ReminderEligibilityTests(ReminderBase):
    def test_due_soon_and_overdue_tasks_are_reminded_with_a_link(self):
        soon = make_task(self.project, self.assignee, title="Soon", due_date=DUE_TOMORROW)
        late = make_task(self.project, self.assignee, title="Late", due_date=YESTERDAY)

        self.run_at()

        soon_row = self.notifications("project_management.task.due_soon").get()
        late_row = self.notifications("project_management.task.overdue").get()
        self.assertEqual(soon_row.link, f"/projects/tasks/{soon.pk}")
        self.assertEqual(late_row.link, f"/projects/tasks/{late.pk}")
        self.assertIn("Soon is due on 21 Dec 2026", soon_row.body)

    def test_tasks_beyond_the_lead_window_are_not_reminded(self):
        make_task(self.project, self.assignee, title="Later", due_date=DUE_IN_TWO_DAYS)
        self.run_at()
        self.assertFalse(self.notifications().exists())

    def test_completed_and_cancelled_tasks_are_excluded(self):
        make_task(self.project, self.assignee, title="Done", status=Task.Status.COMPLETED, due_date=YESTERDAY)
        make_task(self.project, self.assignee, title="Dropped", status=Task.Status.CANCELLED, due_date=YESTERDAY)
        self.run_at()
        self.assertFalse(self.notifications().exists())

    def test_closed_projects_are_excluded(self):
        self.project.status = Project.Status.COMPLETED
        self.project.save(update_fields=["status"])
        make_task(self.project, self.assignee, title="Closed", status=Task.Status.IN_PROGRESS, due_date=YESTERDAY)
        self.run_at()
        self.assertFalse(self.notifications().exists())

    def test_suspended_assignee_is_excluded(self):
        self.assignee.status = CompanyMembership.Status.SUSPENDED
        self.assignee.save(update_fields=["status"])
        make_task(self.project, self.assignee, title="Suspended", due_date=YESTERDAY)
        self.run_at()
        self.assertFalse(self.notifications().exists())
        self.assertFalse(TaskDeadlineReminder.objects.exists())

    def test_removed_project_member_is_excluded(self):
        make_task(self.project, self.assignee, title="Removed", due_date=YESTERDAY)
        self.project.members.filter(membership=self.assignee).update(removed_at=datetime(2026, 12, 1, tzinfo=dt_timezone.utc))
        self.run_at()
        self.assertFalse(self.notifications().exists())

    def test_module_disabled_sends_nothing(self):
        make_task(self.project, self.assignee, title="Hidden", due_date=YESTERDAY)
        disable_project_management(self.company)
        summary = self.run_at()
        self.assertEqual(summary["sent"], 0)
        self.assertFalse(self.notifications().exists())

    def test_lead_days_setting_widens_the_window(self):
        make_task(self.project, self.assignee, title="In two days", due_date=DUE_IN_TWO_DAYS)
        with override_settings(PROJECT_MANAGEMENT_DEADLINE_REMINDER_LEAD_DAYS=2):
            self.run_at()
        self.assertEqual(self.notifications("project_management.task.due_soon").count(), 1)


@override_settings(PROJECT_MANAGEMENT_DEADLINE_REMINDER_LEAD_DAYS=1)
class ReminderDeduplicationTests(ReminderBase):
    def test_repeated_runs_send_each_reminder_once(self):
        make_task(self.project, self.assignee, title="Soon", due_date=DUE_TOMORROW)
        make_task(self.project, self.assignee, title="Late", due_date=YESTERDAY)

        first = self.run_at()
        second = self.run_at()
        third_same_day = self.run_at(datetime(2026, 12, 20, 9, 0, tzinfo=dt_timezone.utc))

        self.assertEqual(first["sent"], 2)
        self.assertEqual(second["sent"], 0)
        self.assertEqual(third_same_day["sent"], 0)
        self.assertEqual(self.notifications().count(), 2)
        self.assertEqual(TaskDeadlineReminder.objects.count(), 2)

    def test_overdue_reminder_repeats_once_per_company_day(self):
        make_task(self.project, self.assignee, title="Still late", due_date=YESTERDAY)
        self.run_at(MORNING_IN_KOLKATA)
        self.run_at(MORNING_IN_KOLKATA)
        self.run_at(datetime(2026, 12, 21, 0, 30, tzinfo=dt_timezone.utc))

        self.assertEqual(self.notifications("project_management.task.overdue").count(), 2)

    def test_preference_that_hides_in_app_does_not_cause_repeat_emails(self):
        NotificationPreference.objects.create(
            user=self.assignee_user, event_type="project_management.task.due_soon", in_app=False, email=True,
        )
        make_task(self.project, self.assignee, title="Quiet", due_date=DUE_TOMORROW)

        with mock.patch("apps.notifications.email_outbox.kick"):
            self.run_at()
            self.run_at()
            self.run_at()

        self.assertEqual(self.notifications().count(), 0)
        self.assertEqual(EmailOutbox.objects.filter(recipient=self.assignee_user).count(), 1)
        self.assertEqual(TaskDeadlineReminder.objects.count(), 1)

    def test_reassigned_task_reminds_the_new_assignee(self):
        new_user = make_user("rem-new@test.invalid")
        new_member = make_membership(new_user, self.company)
        add_member(self.project, new_member, self.manager_user)
        task = make_task(self.project, self.assignee, title="Handed over", due_date=DUE_TOMORROW)

        self.run_at()
        task.assignee = new_member
        task.assignee_membership_id_snapshot = new_member.pk
        task.save(update_fields=["assignee", "assignee_membership_id_snapshot"])
        self.run_at()

        self.assertEqual(Notification.objects.filter(recipient=new_user).count(), 1)
        self.assertEqual(self.notifications().count(), 1)


@override_settings(PROJECT_MANAGEMENT_DEADLINE_REMINDER_LEAD_DAYS=1)
class ReminderTimezoneTests(TestCase):
    def test_company_timezone_decides_overdue(self):
        instant = datetime(2026, 12, 20, 20, 0, tzinfo=dt_timezone.utc)  # 21 Dec in Kiritimati, 20 Dec in Los Angeles
        due = datetime(2026, 12, 20).date()
        for name, zone, expected_event in (
            ("Kiritimati Remind", "Pacific/Kiritimati", "project_management.task.overdue"),
            ("Los Angeles Remind", "America/Los_Angeles", "project_management.task.due_soon"),
        ):
            company = make_company(name, zone)
            enable_project_management(company)
            manager = make_membership(make_user(f"mgr-{company.pk}@test.invalid"), company)
            member_user = make_user(f"mem-{company.pk}@test.invalid")
            member = make_membership(member_user, company)
            project = make_project(company, manager, code=f"PRJ-TZ{company.pk}")
            add_member(project, member, manager.user)
            make_task(project, member, title="Boundary", due_date=due)

            with self.captureOnCommitCallbacks(execute=True):
                send_deadline_reminders(now=instant)

            self.assertEqual(
                Notification.objects.filter(recipient=member_user, event_type=expected_event).count(), 1, name,
            )


@override_settings(PROJECT_MANAGEMENT_DEADLINE_REMINDER_LEAD_DAYS=1)
class ReminderFailureIsolationTests(ReminderBase):
    def test_one_company_failing_does_not_stop_the_others(self):
        broken = make_company("Broken Remind")
        enable_project_management(broken)
        broken_user = make_user("broken-mem@test.invalid")
        broken_member = make_membership(broken_user, broken)
        broken_manager = make_membership(make_user("broken-mgr@test.invalid"), broken)
        broken_project = make_project(broken, broken_manager, code="PRJ-BROKEN")
        add_member(broken_project, broken_member, broken_manager.user)
        make_task(broken_project, broken_member, title="Broken", due_date=YESTERDAY)
        make_task(self.project, self.assignee, title="Healthy", due_date=YESTERDAY)

        real = reminders._remind_company

        def flaky(company, now):
            if company.pk == broken.pk:
                raise RuntimeError("simulated failure")
            return real(company, now)

        with mock.patch.object(reminders, "_remind_company", side_effect=flaky):
            with self.captureOnCommitCallbacks(execute=True):
                summary = send_deadline_reminders(now=MORNING_IN_KOLKATA)

        self.assertEqual(summary["failed_companies"], 1)
        self.assertEqual(self.notifications("project_management.task.overdue").count(), 1)
        self.assertFalse(Notification.objects.filter(recipient=broken_user).exists())


@override_settings(PROJECT_MANAGEMENT_DEADLINE_REMINDER_LEAD_DAYS=1)
class ReminderConcurrencyTests(TransactionTestCase):
    """Two overlapping scheduler runs cannot both record the same reminder.

    The first run holds after it records the ledger row, before it notifies.
    The second run must wait on the uniqueness of that row and then skip it.
    """

    def setUp(self):
        self.company = make_company("Reminder Race")
        enable_project_management(self.company)
        self.manager = make_membership(make_user("race-rem-mgr@test.invalid"), self.company)
        grant(self.manager, "projects.manage_all", "tasks.view_all")
        self.user = make_user("race-rem-mem@test.invalid")
        self.member = make_membership(self.user, self.company)
        self.project = make_project(self.company, self.manager, code="PRJ-RRACE")
        add_member(self.project, self.member, self.manager.user)
        self.task = make_task(self.project, self.member, title="Racing", due_date=YESTERDAY)

    def test_overlapping_runs_notify_once(self):
        hold = HoldAt("first", reminders.notify)
        racer = Racer()
        with mock.patch.object(reminders, "notify", hold), mock.patch(
            "apps.notifications.email_outbox.kick",
        ):
            racer.start("first", send_deadline_reminders, now=MORNING_IN_KOLKATA)
            self.assertTrue(hold.reached.wait(15), "first run never reached notify")
            racer.start("second", send_deadline_reminders, now=MORNING_IN_KOLKATA)
            racer.wait_until_blocked()
            hold.release.set()

        outcomes = racer.finish()
        self.assertEqual(outcomes["first"][0], "ok")
        self.assertEqual(outcomes["second"][0], "ok")
        self.assertEqual(outcomes["first"][1]["sent"] + outcomes["second"][1]["sent"], 1)
        self.assertEqual(Notification.objects.filter(recipient=self.user).count(), 1)
        self.assertEqual(TaskDeadlineReminder.objects.filter(task=self.task).count(), 1)


@override_settings(PROJECT_MANAGEMENT_DEADLINE_REMINDER_LEAD_DAYS=1)
class ReminderDurabilityTests(ReminderBase):
    """Ledger and notification commit together, or neither does.

    External delivery (WebSocket push, email enqueue) runs after commit. Its
    failure is logged and does not undo the committed reminder.
    """

    def test_notification_failure_rolls_back_the_ledger_so_a_retry_sends(self):
        make_task(self.project, self.assignee, title="Retry me", due_date=YESTERDAY)

        with mock.patch.object(reminders, "notify", side_effect=RuntimeError("database write failed")):
            failed = self.run_at()

        self.assertEqual(failed["failed_tasks"], 1)
        self.assertFalse(TaskDeadlineReminder.objects.exists())
        self.assertFalse(self.notifications().exists())

        retried = self.run_at()
        self.assertEqual(retried["sent"], 1)
        self.assertEqual(TaskDeadlineReminder.objects.count(), 1)
        self.assertEqual(self.notifications("project_management.task.overdue").count(), 1)

    def test_delivery_failure_after_commit_keeps_the_record_and_never_resends(self):
        make_task(self.project, self.assignee, title="Push fails", due_date=YESTERDAY)

        with mock.patch("apps.notifications.realtime.push_created", side_effect=ConnectionError("websocket down")):
            with self.assertLogs("apps.notifications.services", level="ERROR"):
                self.run_at()

        self.assertEqual(TaskDeadlineReminder.objects.count(), 1)
        self.assertEqual(self.notifications("project_management.task.overdue").count(), 1)

        again = self.run_at()
        self.assertEqual(again["sent"], 0)
        self.assertEqual(self.notifications("project_management.task.overdue").count(), 1)
