"""Assistant answers must show exactly what the matching endpoint shows to the same person."""
from datetime import timedelta
from unittest.mock import patch

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext, override_settings
from django.utils import timezone

from apps.assistant.provider import Plan
from apps.assistant.tests.support import PROVIDER, AssistantMixin

from ..dates import company_today
from ..models import Project, TaskSubmission
from .support import (
    API, add_member, add_pending_submission, add_review, enable_project_management, grant, make_company, make_membership,
    make_project, make_task, make_user,
)


class ProjectManagementAssistantTests(AssistantMixin, TestCase):
    def setUp(self):
        self.company, self.rival = make_company("Bot Co"), make_company("Rival Co")
        enable_project_management(self.company)
        enable_project_management(self.rival)
        self.switch_on(self.company)
        person = lambda name, *codes: (lambda member: (grant(member, *codes), member)[1])(make_membership(make_user(f"{name}@bot.test"), self.company))
        self.own = person("own", "tasks.view_own", "projects.view_own", "submissions.view_own")
        self.lead = person("lead", "tasks.view_own", "tasks.view_project", "projects.view_own", "submissions.review",
                           "projects.manage_assigned", "tasks.update")
        self.boss = person("boss", "tasks.view_all", "projects.view_all", "submissions.view_all")
        self.reviewer = person("reviewer", "submissions.review")
        self.nobody = person("nobody")
        today = company_today(self.company)
        self.web = make_project(self.company, self.lead, code="WEB", name="Website Redesign")
        self.app = make_project(self.company, self.boss, code="APP", name="Website App")
        self.hidden = make_project(self.company, self.boss, code="HID", name="Apollo")
        for project in (self.web, self.app):
            add_member(project, self.own, self.boss.user)
        self.late = make_task(self.web, self.own, title="Late", due_date=today - timedelta(days=2), priority="high")
        self.now = make_task(self.web, self.own, title="Now", due_date=today)
        self.done = make_task(self.web, self.own, title="Done", status="completed", due_date=today - timedelta(days=40))
        self.lead_task = make_task(self.web, self.lead, title="Lead only", due_date=today - timedelta(days=1))
        self.secret = make_task(self.hidden, self.boss, title="Secret launch", due_date=today - timedelta(days=1))
        other = make_membership(make_user("x@rival.test"), self.rival)
        make_task(make_project(self.rival, other, code="RIV", name="Rival Website"), other, title="Rival task", due_date=today)

    def ids(self, turn):
        return [row["target"]["id"] for row in self.rows(turn)]

    def endpoint(self, member, query):
        data = self.client_for(member).get(f"{API}tasks/?{query}").data
        return [str(row["id"]) for row in data["results"]]

    def test_my_tasks_matches_screen(self):
        for bucket in ("all", "todo", "overdue", "completed", "open", "upcoming"):
            for member in (self.own, self.lead):
                turn = self.run_tool(member, "pm.my_tasks", bucket=bucket)
                expected = self.endpoint(member, f"mine=true&bucket={bucket}")
                self.assertEqual((self.ids(turn), self.total(turn)), (expected, len(expected)), bucket)

    def test_team_tasks_match_screen_and_are_labelled(self):
        for member, scope in ((self.lead, "Tasks in your projects, and tasks assigned to you"), (self.boss, "All company tasks")):
            turn = self.run_tool(member, "pm.team_tasks", bucket="overdue")
            self.assertEqual(self.ids(turn), self.endpoint(member, "bucket=overdue"))
            self.assertEqual(turn["scope"], scope)

    def test_view_all_only_user_cannot_use_my_tasks(self):
        turn = self.run_tool(self.boss, "pm.my_tasks")
        self.assertTrue(turn["reset"])
        self.assertEqual(turn["cards"], [])

    def test_user_without_access_gets_nothing(self):
        for tool in ("pm.my_tasks", "pm.team_tasks", "pm.project_tasks", "pm.project_progress", "pm.my_projects",
                     "pm.task_details", "pm.pending_reviews", "pm.my_submissions"):
            self.assertEqual(self.run_tool(self.nobody, tool)["cards"], [], tool)

    def test_long_lists_show_ten_rows_and_the_true_total(self):
        for number in range(12):
            make_task(self.web, self.own, title=f"Extra {number}")
        turn = self.run_tool(self.own, "pm.my_tasks", bucket="todo")
        self.assertEqual((len(self.rows(turn)), self.total(turn)), (10, 14))
        self.assertIn("14 pending tasks", turn["message"])

    def test_completed_period_uses_the_finish_date(self):
        turn = self.run_tool(self.own, "pm.my_tasks", bucket="completed", period="today")
        self.assertEqual(self.ids(turn), [str(self.done.pk)])
        self.assertIn("1 completed task finished", turn["message"])

    def test_hidden_and_missing_project_same_reply(self):
        for tool in ("pm.project_tasks", "pm.project_progress", "pm.my_tasks"):
            replies = [self.run_tool(self.own, tool, project=name) for name in ("Apollo", "Nonexistent", "Rival Website")]
            self.assertEqual({reply["message"] for reply in replies}, {"I couldn’t find a project you can access with that name."})
            self.assertEqual({str(reply["cards"]) for reply in replies}, {"[]"})

    def test_several_matches_ask_and_the_choice_is_checked_again(self):
        client, caps = self.start(self.own)
        with override_settings(**PROVIDER), patch("apps.assistant.provider.plan",
                                                  return_value=Plan("pm.project_tasks", {"project": "website", "bucket": "overdue"}, 1, 1, "m")):
            turn = self.say(client, caps["context"], "late work in website").data
        self.assertEqual([item["label"] for item in turn["choices"]], ["Website App (APP)", "Website Redesign (WEB)"])
        answer = self.say(client, turn["context"], choice=turn["choices"][1]["choice"]).data
        self.assertEqual(self.ids(answer), [str(self.late.pk)])
        self.web.members.update(removed_at=timezone.now())
        self.assertEqual(self.say(client, turn["context"], choice=turn["choices"][1]["choice"]).data["cards"], [])

    def test_project_scope_is_labelled_and_totals_match(self):
        for member, scope, total in ((self.own, "Your tasks in this project", 3), (self.lead, "All tasks in this project", 4)):
            turn = self.run_tool(member, "pm.project_tasks", project="WEB")
            self.assertEqual((turn["scope"], self.total(turn)), (scope, total))
            progress = self.run_tool(member, "pm.project_progress", project="Website Redesign")
            data = self.client_for(member).get(f"{API}projects/{self.web.pk}/tasks/").data
            self.assertEqual(progress["scope"], scope)
            self.assertIn(f"{data['summary']['progress_percent']}% complete", progress["message"])

    def test_removed_member_sees_no_project(self):
        self.web.members.filter(membership=self.own).update(removed_at=timezone.now())
        self.assertEqual(self.run_tool(self.own, "pm.project_progress", project="Website Redesign")["cards"], [])

    def test_my_projects(self):
        self.assertEqual(self.total(self.run_tool(self.own, "pm.my_projects")), 2)
        self.assertEqual(self.total(self.run_tool(self.boss, "pm.my_projects", status="active")), 3)
        self.assertEqual(self.run_tool(self.boss, "pm.my_projects", status="archived")["message"], "No archived projects.")

    def test_task_details(self):
        turn = self.run_tool(self.lead, "pm.task_details", task="late")
        self.assertEqual(turn["message"], "Late is to do.")
        self.assertIn("Edit task", str(turn["cards"]))
        self.assertNotIn("Edit task", str(self.run_tool(self.own, "pm.task_details", task=self.late.code)))
        hidden = self.run_tool(self.own, "pm.task_details", task="Secret launch")
        self.assertEqual(hidden["message"], self.run_tool(self.own, "pm.task_details", task="No such thing")["message"])

    def test_pending_reviews(self):
        self.late.status = "in_review"
        self.late.save()
        add_pending_submission(self.late, reviewer=self.reviewer)
        turn = self.run_tool(self.reviewer, "pm.pending_reviews")
        self.assertIn("0 reviews waiting for you", turn["message"])  # not a project member, so cannot decide
        add_member(self.web, self.reviewer, self.boss.user)
        row = self.rows(self.run_tool(self.reviewer, "pm.pending_reviews", only_mine=True))[0]
        self.assertEqual(row["badge"], "Waiting for you")
        self.assertNotIn("target", row)  # no permission to open tasks
        self.assertNotIn("@", str(row))
        boss = self.run_tool(self.boss, "pm.pending_reviews")
        self.assertEqual((self.rows(boss)[0]["badge"], self.rows(boss)[0]["target"]["id"]), ("Another reviewer", str(self.late.pk)))

    def test_my_submissions(self):
        add_review(self.late, "changes_requested", reviewer=self.lead, feedback="private words")
        add_pending_submission(self.late, reviewer=self.lead)
        TaskSubmission.objects.create(task=self.now, version=1, submitter=self.own, submitter_membership_id_snapshot=self.own.pk,
                                      subject=self.own, subject_membership_id_snapshot=self.own.pk, status="draft")
        turn = self.run_tool(self.own, "pm.my_submissions", period="today")
        self.assertEqual([row["badge"] for row in self.rows(turn)], ["Awaiting review", "Changes requested"])
        self.assertNotIn("private words", str(turn))

    def test_unclear_project_offers_visible_projects_only(self):
        turn = self.run_tool(self.own, "pm.project_progress")
        self.assertEqual(len(turn["choices"]), 2)
        self.assertNotIn("Apollo", str(turn["choices"]))

    def test_no_business_writes(self):
        self.late.status = "in_review"
        self.late.save()
        add_pending_submission(self.late, reviewer=self.lead)
        for tool, args in (("pm.my_tasks", {}), ("pm.team_tasks", {}), ("pm.project_tasks", {"project": "WEB"}), ("pm.project_progress", {"project": "WEB"}),
                           ("pm.my_projects", {}), ("pm.task_details", {"task": "Late"}), ("pm.pending_reviews", {})):
            with CaptureQueriesContext(connection, ) as queries:
                self.run_tool(self.lead, tool, **args)
            writes = [row["sql"] for row in queries if row["sql"].split()[0] in ("INSERT", "UPDATE", "DELETE") and "assistant_" not in row["sql"]]
            self.assertEqual(writes, [], tool)
        self.assertEqual(Project.objects.count(), 4)
