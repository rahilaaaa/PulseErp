"""One person in two companies: signed in to Alpha, no answer may contain anything from Zeta."""
import json
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.test import TestCase
from django.test.utils import override_settings

from apps.assistant.context import sign
from apps.assistant.provider import Plan
from apps.assistant.registry import catalog
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.company_modules.models import CompanyModule
from apps.memberships.models import MembershipRole
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_hrms.models import AttendanceRecord, CompanyHoliday, Employee, LeaveRequest, LeaveType
from pulse_plugin_project_management.dates import company_today
from pulse_plugin_project_management.tests.support import (
    add_member, add_pending_submission, enable_project_management, make_company, make_membership, make_project, make_task, make_user,
)

from .support import PROVIDER, AssistantMixin

# Every tool, how it is asked, and what Alpha's own answer must contain. A new tool needs a line here.
CASES = {
    "core.help": ({"article": "submit-work"}, "Submit work"),
    "core.open_page": ({"page": "my-tasks"}, "My Tasks"),
    "pm.my_tasks": ({}, "Alpha own task"),
    "pm.team_tasks": ({}, "Alpha colleague task"),
    "pm.project_tasks": ({"project": "Alpha Project"}, "Alpha own task"),
    "pm.project_progress": ({"project": "Alpha Project"}, "Alpha Project is"),
    "pm.my_projects": ({}, "Alpha Project"),
    "pm.task_details": ({"task": "Alpha own task"}, "Alpha own task is"),
    "pm.pending_reviews": ({}, "Alpha colleague task"),
    "pm.my_submissions": ({}, "Alpha own task"),
    "hrms.my_leave_balance": ({}, "Alpha Leave"),
    "hrms.my_leave_requests": ({}, "Alpha Leave"),
    "hrms.my_attendance": ({"period": "today"}, "1 attendance record "),
    "hrms.holidays": ({}, "Alpha Day"),
    "hrms.team_attendance": ({"period": "today"}, "Alphacolleague"),
    "hrms.leave_approvals": ({}, "Alphacolleague"),
    "hrms.employee_info": ({"name": "Alphacolleague"}, "Alphacolleague"),
}


class IsolationTests(AssistantMixin, TestCase):
    def setUp(self):
        self.switch_on()
        limit = patch("apps.assistant.limits.USER_PER_MINUTE", 1000)
        limit.start()
        self.addCleanup(limit.stop)
        ModuleCatalog.objects.get_or_create(key="hrms", defaults={
            "name": "HRMS", "version": "1.0", "status": ModuleCatalog.Status.AVAILABLE, "is_registered": True})
        self.user = make_user("both@tenants.test")
        # Zeta holds more of everything, so a leaked count would show as well as a leaked name.
        self.alpha, self.zeta = self.build("Alpha", 1), self.build("Zeta", 3)

    def allow(self, membership, codenames):
        role = CompanyRole.objects.create(company=membership.company, slug=f"all-{membership.pk}", name=f"All {membership.pk}")
        MembershipRole.objects.create(membership=membership, role=role)
        for codename in codenames:
            permission, _ = Permission.objects.get_or_create(codename=codename, defaults={
                "name": codename, "module_key": codename.split(".")[0], "is_active": True})
            RolePermission.objects.create(role=role, permission=permission)

    def build(self, name, count):
        company = make_company(f"{name} Co")
        enable_project_management(company)
        CompanyModule.objects.create(company=company, module_key="hrms", status=CompanyModule.Status.INSTALLED, is_enabled=True)
        me = make_membership(self.user, company)
        colleague = make_membership(make_user(f"{name.lower()}colleague@tenants.test"), company)
        self.allow(me, {code for item in (*catalog().tools.values(), *catalog().articles)
                        for code in (*item.any_of, *getattr(item, "all_of", ()))})
        today = company_today(company)
        now = datetime(today.year, today.month, today.day, 9, tzinfo=ZoneInfo(company.timezone))
        people = [Employee.objects.create(company=company, membership=member, employee_number=f"{name}-{index}",
                                          first_name=f"{name}{label}", joining_date=date(2025, 1, 1))
                  for index, (member, label) in enumerate(((me, "me"), (colleague, "colleague")))]
        people[1].reporting_manager = people[0]
        people[1].save()
        leave = LeaveType.objects.create(company=company, name=f"{name} Leave", annual_allocation=10)
        built = SimpleNamespace(company=company, me=me, name=name, employee=people[1], targets=set())
        for index in range(count):
            project = make_project(company, me, code=f"{name[0]}{index}", name=f"{name} Project" + " again" * index)
            add_member(project, colleague, self.user)
            own = make_task(project, me, title=f"{name} own task", due_date=today)
            theirs = make_task(project, colleague, title=f"{name} colleague task", due_date=today, status="in_review")
            add_pending_submission(own, reviewer=colleague)
            add_pending_submission(theirs, reviewer=me)
            CompanyHoliday.objects.create(company=company, date=today + timedelta(days=index + 1), name=f"{name} Day")
            for person in people:
                AttendanceRecord.objects.create(company=company, employee=person, check_in_at=now, check_out_at=now + timedelta(hours=1),
                                                attendance_date=today, status="present")
                LeaveRequest.objects.create(company=company, employee=person, leave_type=leave, start_date=today, end_date=today,
                                            duration=1, reason="x", status="pending")
            built.targets |= {("project", str(project.pk)), ("task", str(own.pk)), ("task", str(theirs.pk))}
            built.project, built.task = project, own
        built.targets |= {("employee", str(person.pk)) for person in people}
        return built

    def assert_only(self, tenant, other, turn):
        self.assertNotIn(other.name.lower(), json.dumps({**turn, "context": "", "choices": [item["label"] for item in turn["choices"]]}).lower())
        shown = {(row["target"]["type"], str(row["target"]["id"])) for card in turn["cards"] if card["kind"] == "list"
                 for row in card["rows"] if row.get("target")}
        self.assertLessEqual(shown, tenant.targets)
        self.assertFalse(shown & other.targets)

    def test_every_tool_answers_from_one_company_only(self):
        self.assertEqual(set(CASES), {"core.help", "core.open_page", *catalog().tools}, "Add a case for each tool.")
        for tool, (args, expected) in CASES.items():
            for tenant, other in ((self.alpha, self.zeta), (self.zeta, self.alpha)):
                with self.subTest(tool=tool, company=tenant.name):
                    swap = lambda text: text.replace("Alpha", tenant.name)
                    turn = self.run_tool(tenant.me, tool, **{key: swap(value) for key, value in args.items()})
                    self.assert_only(tenant, other, turn)
                    if tenant is self.alpha:
                        self.assertIn(expected, json.dumps(turn, ensure_ascii=False))
                        for card in turn["cards"]:
                            if card["kind"] == "list":
                                self.assertLessEqual(card["total"], 2)

    def test_names_from_another_company_find_nothing(self):
        for tool, arg, value in (("pm.my_tasks", "project", "Zeta Project"), ("pm.team_tasks", "project", "Zeta Project"),
                                 ("pm.project_tasks", "project", "Zeta Project"), ("pm.project_progress", "project", "Zeta Project"),
                                 ("pm.task_details", "task", "Zeta own task"), ("hrms.employee_info", "name", "Zetacolleague")):
            with self.subTest(tool):
                self.assert_only(self.alpha, self.zeta, self.run_tool(self.alpha.me, tool, **{arg: value}))

    def test_record_ids_from_another_company_open_nothing(self):
        """Even correctly signed for this person, an ID is only looked up inside the current company."""
        client, caps = self.start(self.alpha.me)
        owner = SimpleNamespace(owner=[self.user.pk, self.alpha.company.pk, self.alpha.me.pk])
        for tool, arg, record in (("pm.my_tasks", "project", self.zeta.project), ("pm.project_tasks", "project", self.zeta.project),
                                  ("pm.project_progress", "project", self.zeta.project), ("pm.task_details", "task", self.zeta.task),
                                  ("hrms.employee_info", "name", self.zeta.employee)):
            with self.subTest(tool):
                choice = sign(owner, "choice", {"tool": tool, "args": {arg: f"id:{record.pk}"}})
                response = self.say(client, caps["context"], choice=choice)
                self.assertEqual(response.status_code, 200)
                self.assert_only(self.alpha, self.zeta, response.data)
        for kind, record in (("project", self.zeta.project), ("task", self.zeta.task), ("employee", self.zeta.employee)):
            with self.subTest(kind):
                context = sign(owner, "context", {"last": None, "refs": [{"type": kind, "id": str(record.pk)}]})
                response = self.say(client, context, "open the first one")
                self.assertEqual(response.data["message"], "That item is no longer available to you.")
                self.assert_only(self.alpha, self.zeta, response.data)

    def test_suggestions_stay_in_one_company(self):
        client, caps = self.start(self.alpha.me)
        self.assertTrue(caps["suggestions"])
        for item in caps["suggestions"]:
            with self.subTest(item["label"]):
                self.assert_only(self.alpha, self.zeta, self.say(client, caps["context"], choice=item["choice"]).data)

    def test_a_permission_in_one_company_gives_nothing_in_another(self):
        MembershipRole.objects.filter(membership=self.alpha.me).delete()
        self.assertEqual(self.start(self.alpha.me)[1]["suggestions"], [])
        self.assertTrue(self.start(self.zeta.me)[1]["suggestions"])
        with override_settings(**PROVIDER), patch("apps.assistant.provider.plan") as plan:
            plan.return_value = Plan("pm.my_tasks", {}, 1, 1, "m")
            self.assertEqual(self.ask(self.alpha.me, "a free text question")["cards"], [])
            offered = {tool["name"] for tool in plan.call_args.args[1]}
        self.assertEqual(offered, {"core.help", "core.open_page"})
