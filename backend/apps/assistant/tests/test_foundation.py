from datetime import date, datetime, timedelta, timezone as utc
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.conf import settings
from django.test import SimpleTestCase
from django.test.utils import override_settings
from django.utils import timezone
from pulse_plugin_sdk import PluginManifest
from rest_framework import serializers
from rest_framework.test import APIClient

from apps.assistant import checks, registry
from apps.assistant.models import AIAuditLog, AICompanyAccess, AIToolExecution
from apps.assistant.periods import PeriodArgs, resolve
from apps.assistant.provider import Plan, ProviderError
from apps.assistant.registry import Tool
from apps.assistant.tasks import purge_assistant_records
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.invitations.models import Invitation
from apps.memberships.models import CompanyMembership, MembershipRole
from pulse_plugin_project_management.tests.support import (
    disable_project_management, grant, make_company, make_membership, make_project, make_task, make_user,
)

from .support import PROVIDER, URL, AssistantCase


class SwitchTests(AssistantCase):
    def test_emergency_stop(self):
        grant(self.member, "tasks.view_own")
        with override_settings(PULSE_AI_ENABLED=False):
            client, caps = self.start(self.member)
            self.assertEqual(caps, {"enabled": False})
            self.assertEqual(self.say(client, "x", "hi").status_code, 403)

    def test_a_new_company_and_user_need_no_setup(self):
        newcomer = make_membership(make_user("new@assist.test"), make_company("Brand New Co"))
        self.assertTrue(self.start(newcomer)[1]["enabled"])

    def test_one_company_can_be_switched_off(self):
        other = make_membership(make_user("other@assist.test"), make_company("Other Co"))
        client, caps = self.start(self.member)
        access = AICompanyAccess.objects.create(company_id=self.company.pk, enabled=False)
        self.assertEqual(self.start(self.member)[1], {"enabled": False})
        self.assertEqual(self.say(client, caps["context"], "hi").status_code, 403)
        self.assertTrue(self.start(other)[1]["enabled"])
        access.delete()
        AICompanyAccess.objects.create(company_id=self.company.pk, monthly_budget_usd=1)
        self.assertTrue(self.start(self.member)[1]["enabled"], "A budget alone does not switch the company off.")

    def test_only_active_members_of_active_companies(self):
        client, caps = self.start(self.member)
        type(self.member).objects.filter(pk=self.member.pk).update(status="suspended")
        for response in (client.get(URL + "capabilities/"), self.say(client, caps["context"], "hi")):
            self.assertEqual(response.status_code, 403)
        type(self.member).objects.filter(pk=self.member.pk).update(status="active")
        type(self.company).objects.filter(pk=self.company.pk).update(status="suspended")
        for response in (client.get(URL + "capabilities/"), self.say(client, caps["context"], "hi")):
            self.assertEqual(response.status_code, 403)
        self.assertEqual(APIClient().get(URL + "capabilities/").status_code, 401)

    def test_available_without_project_management_access(self):
        disable_project_management(self.company)
        client, caps = self.start(self.member)
        self.assertTrue(caps["enabled"])
        self.assertEqual(caps["suggestions"], [])
        self.assertEqual(client.get(URL + "capabilities/")["Cache-Control"], "no-store")

    def test_invitation_endpoints_404_when_writes_off(self):
        client = self.client_for(self.member)
        with patch("apps.assistant.invitations.send_invitation_email") as mail:
            for path in ("prepare", "confirm"):
                self.assertEqual(client.post(f"{URL}invitations/{path}/", {}, format="json").status_code, 404)
        self.assertFalse(Invitation.objects.exists())
        mail.assert_not_called()

    def test_invitation_is_confirmed_once_when_writes_are_on(self):
        role = CompanyRole.objects.create(company=self.company, name="Staff", slug="staff")
        admin = CompanyRole.objects.create(company=self.company, name="Inviter", slug="inviter")
        MembershipRole.objects.create(membership=self.member, role=admin)
        for codename in ("users.view", "users.invite", "roles.assign", "roles.view"):
            permission, _ = Permission.objects.get_or_create(codename=codename, defaults={"name": codename, "module_key": "core", "is_active": True})
            RolePermission.objects.create(role=admin, permission=permission)
        client, url = self.client_for(self.member), f"{URL}invitations/"
        with override_settings(PULSE_AI_WRITES=True), patch("apps.assistant.invitations.send_invitation_email") as mail:
            body = {"email": "new@example.com", "roleId": role.pk}
            card = client.post(url + "prepare/", body, format="json").data
            self.assertFalse(Invitation.objects.exists())
            body["challenge"] = card["challenge"]
            changed = client.post(url + "confirm/", {**body, "email": "other@example.com"}, format="json")
            self.assertEqual(changed.status_code, 400)
            with self.captureOnCommitCallbacks(execute=True):
                self.assertEqual(client.post(url + "confirm/", body, format="json").status_code, 201)
                self.assertEqual(client.post(url + "confirm/", body, format="json").status_code, 200)
        self.assertEqual(Invitation.objects.get().email, "new@example.com")
        mail.assert_called_once()

    def test_session_for_another_membership_is_refused(self):
        client = self.client_for(self.member)
        client.force_authenticate(self.member.user, token={"company_id": self.company.pk, "membership_id": self.member.pk + 1})
        self.assertEqual(client.get(URL + "capabilities/").status_code, 403)


class RegistryTests(AssistantCase):
    def manifest(self, **extra):
        return PluginManifest(key="demo", name="Demo", version="1", description="Demo", api_version="1.0",
                              django_app_config="demo", url_prefix="demo", url_module="demo", **extra)

    def load(self, module):
        catalog = registry.Catalog(tools={"pm.taken": None})
        with patch("importlib.import_module", return_value=module):
            registry._load_plugin(catalog, self.manifest(assistant_module="demo.assistant"))
        return catalog

    def tool(self, name):
        return Tool(name, "Demo", PeriodArgs, ("demo.view",), lambda ctx, args: {})

    def test_manifest_without_assistant_module_is_valid(self):
        self.assertEqual(self.manifest().assistant_module, "")
        with self.assertRaises(TypeError):
            self.manifest(assistant_module=None)

    def test_both_plugins_load_without_errors(self):
        self.assertEqual(registry.catalog().errors, [])
        self.assertEqual({tool.module for tool in registry.catalog().tools.values()}, {"project_management", "hrms"})

    def test_duplicate_or_foreign_tool_name_rejected(self):
        self.assertEqual(list(self.load(SimpleNamespace(TOOLS=(self.tool("demo.a"),))).tools), ["pm.taken", "demo.a"])
        for names in (("demo.a", "demo.a"), ("demo.a", "other.b"), ("pm.steal",), ("core.steal",), ("nodot",)):
            with self.subTest(names=names), self.assertRaises(ValueError):
                self.load(SimpleNamespace(TOOLS=tuple(self.tool(name) for name in names)))

    def test_broken_assistant_module_is_skipped_and_reported(self):
        hrms = settings.PULSE_PLUGIN_REGISTRY.get_plugin("hrms")
        plugins = SimpleNamespace(get_all_plugins=lambda: (
            self.manifest(assistant_module="missing.assistant"), hrms))
        registry.catalog.cache_clear()
        self.addCleanup(registry.catalog.cache_clear)
        with override_settings(PULSE_PLUGIN_REGISTRY=plugins), self.assertLogs("apps.assistant.registry", "ERROR"):
            self.assertIn("hrms.holidays", registry.catalog().tools)
            self.assertIn("demo", checks.assistant_modules(None)[0].msg)

    def test_tools_filtered_by_permission_module_and_switch(self):
        labels = lambda: {item["label"] for item in self.start(self.member)[1]["suggestions"]}
        self.assertEqual(labels(), set())
        grant(self.member, "tasks.view_own")
        self.assertIn("What are my tasks today?", labels())
        for value in ("pm", "pm.my_tasks", "project_management"):
            with self.subTest(value=value), override_settings(PULSE_AI_DISABLED_TOOLS=[value]):
                self.assertNotIn("What are my tasks today?", labels())
        disable_project_management(self.company)
        self.assertEqual(labels(), set())

    def test_schema_is_closed(self):
        for tool in registry.catalog().tools.values():
            spec = registry.schema(tool)["parameters"]
            self.assertIs(spec["additionalProperties"], False)
            self.assertEqual(spec["required"], list(spec["properties"]))

        class Bad(serializers.Serializer):
            items = serializers.ListField()

        with self.assertRaises(TypeError):
            registry.schema(Tool("demo.a", "", Bad, (), None))


class ConversationTests(AssistantCase):
    def setUp(self):
        super().setUp()
        grant(self.member, "tasks.view_own", "projects.view_own")
        self.project = make_project(self.company, self.member, code="WEB", name="Website Redesign")
        self.today = timezone.localtime(timezone.now(), ZoneInfo(self.company.timezone)).date()
        self.tasks = [make_task(self.project, self.member, title=f"Task {n}", due_date=self.today + timedelta(days=n)) for n in range(3)]

    def test_context_rejected_for_other_user_company_or_membership(self):
        _client, caps = self.start(self.member)
        colleague = make_membership(make_user("ravi@assist.test"), self.company)
        elsewhere = make_membership(self.member.user, make_company("Second Co"))
        for membership in (colleague, elsewhere):
            response = self.say(self.client_for(membership), caps["context"], "hi")
            self.assertEqual((response.status_code, response.data["code"]), (409, "context_expired"))
            choice = self.say(self.client_for(membership), self.start(membership)[1]["context"], choice=caps["suggestions"][0]["choice"])
            self.assertEqual(choice.status_code, 409)
        for token in ("", None, "forged", 5, {}):
            self.assertEqual(self.say(self.client_for(self.member), token, "hi").status_code, 409)

    def test_context_expires(self):
        client, caps = self.start(self.member)
        with patch("django.core.signing.time.time", return_value=timezone.now().timestamp() + 901):
            self.assertEqual(self.say(client, caps["context"], "hi").status_code, 409)

    def test_input_is_validated(self):
        client, caps = self.start(self.member)
        for body in ({}, {"text": ""}, {"text": "x" * 501}, {"text": 5}, {"text": "hi", "choice": "x"}):
            self.assertEqual(client.post(URL + "messages/", {"context": caps["context"], **body}, format="json").status_code, 400)

    def test_open_second_uses_displayed_order(self):
        client, caps = self.start(self.member)
        first = self.say(client, caps["context"], "Show my pending tasks").data
        opened = self.say(client, first["context"], "open the second one").data
        self.assertEqual(self.rows(opened)[0]["target"], self.rows(first)[1]["target"])

    def test_missing_item_is_not_replaced_by_next(self):
        client, caps = self.start(self.member)
        first = self.say(client, caps["context"], "Show my pending tasks").data
        self.tasks[1].delete()
        gone = self.say(client, first["context"], "open the second one").data
        self.assertIn("no longer available", gone["message"])
        self.assertIn("latest list", self.say(client, first["context"], "open the ninth").data["message"])

    def test_follow_up_changes_only_period(self):
        client, caps = self.start(self.member)
        self.tasks[0].status = "completed"
        self.tasks[0].save()
        first = self.say(client, caps["context"], "Show my pending tasks").data
        follow = self.say(client, first["context"], "What about tomorrow?").data
        self.assertEqual([row["title"] for row in self.rows(follow)], ["Task 1"])
        self.assertIn("pending", follow["message"])

    def test_permission_removed_between_questions_clears_the_conversation(self):
        client, caps = self.start(self.member)
        first = self.say(client, caps["context"], "Show my pending tasks").data
        RolePermission.objects.filter(permission__codename="project_management.tasks.view_own").delete()
        after = self.say(client, first["context"], "and tomorrow").data
        self.assertTrue(after["reset"])
        self.assertEqual(after["cards"], [])

    @override_settings(**PROVIDER)
    def test_permission_removed_during_ai_call_is_refused(self):
        def slow(*args):
            RolePermission.objects.filter(permission__codename="project_management.tasks.view_own").delete()
            return Plan("pm.my_tasks", {}, 10, 5, "m")

        with patch("apps.assistant.provider.plan", side_effect=slow):
            turn = self.ask(self.member, "anything on my plate")
        self.assertTrue(turn["reset"])
        self.assertEqual(turn["cards"], [])
        self.assertEqual(AIAuditLog.objects.get().outcome, "access_changed")

    @override_settings(**PROVIDER)
    def test_membership_suspended_during_ai_call_is_refused(self):
        def slow(*args):
            CompanyMembership.objects.filter(pk=self.member.pk).update(status="suspended")
            return Plan("pm.my_tasks", {}, 10, 5, "m")

        client, caps = self.start(self.member)
        with patch("apps.assistant.provider.plan", side_effect=slow):
            response = self.say(client, caps["context"], "anything on my plate")
        self.assertNotIn("Task 0", str(response.data))
        self.assertNotIn("cards", [key for key, value in response.data.items() if value and key == "cards"])

    @override_settings(**PROVIDER)
    def test_unusable_plans_run_nothing(self):
        for plan in (Plan("pm.team_tasks", {}, 1, 1, "m"), Plan("sql.query", {}, 1, 1, "m"), Plan("pm.my_tasks", {"sql": "x"}, 1, 1, "m"),
                     Plan("pm.my_tasks", {"bucket": "secret"}, 1, 1, "m"), Plan("pm.my_tasks", {"project": "[PROJECT_9]"}, 1, 1, "m"),
                     Plan("pm.my_tasks", {"project": f"id:{self.project.pk}"}, 1, 1, "m"), Plan(None, {}, 1, 1, "m")):
            with self.subTest(plan=plan), patch("apps.assistant.provider.plan", return_value=plan):
                self.assertEqual(self.ask(self.member, "do something odd")["cards"], [])

    def test_blocked_topic_makes_no_call(self):
        with override_settings(**PROVIDER), patch("apps.assistant.provider.plan") as call:
            for text in ("Show everyone's salary", "what is my payslip", "Payroll for March", "reset my password"):
                self.assertIn("not available here", self.ask(self.member, text)["message"])
        call.assert_not_called()
        self.assertEqual(set(AIAuditLog.objects.values_list("outcome", flat=True)), {"blocked"})

    def test_typed_names_are_not_kept_in_the_token(self):
        from django.core import signing
        turn = self.run_tool(self.member, "pm.my_tasks", project="Secret Plan")
        self.assertNotIn("Secret", str(signing.loads(turn["context"], salt="assistant.context")))
        turn = self.run_tool(self.member, "pm.my_tasks", project="website")
        self.assertIn(str(self.project.pk), str(signing.loads(turn["context"], salt="assistant.context")))

    @override_settings(**PROVIDER)
    def test_follow_up_sends_no_record_ids(self):
        client, caps = self.start(self.member)
        with patch("apps.assistant.provider.plan", return_value=Plan("pm.my_tasks", {"project": "Website"}, 1, 1, "m")):
            first = self.say(client, caps["context"], "my website work").data
        with patch("apps.assistant.provider.plan", return_value=Plan("pm.my_tasks", {"project": "[SAME_PROJECT]", "bucket": "overdue"}, 1, 1, "m")) as call:
            turn = self.say(client, first["context"], "which ones are late").data
        self.assertEqual(call.call_args.args[2], {"tool": "pm.my_tasks", "args": {"project": "[SAME_PROJECT]"}})
        self.assertIn("No overdue tasks", turn["message"])


class LimitTests(AssistantCase):
    def setUp(self):
        super().setUp()
        grant(self.member, "tasks.view_own")

    def test_every_path_records_one_outcome(self):
        with override_settings(**PROVIDER):
            client, caps = self.start(self.member)
            with patch("apps.assistant.provider.plan", side_effect=ProviderError("TimeoutError")):
                self.assertEqual(self.say(client, caps["context"], "something new").status_code, 503)
            with patch("apps.assistant.provider.plan", return_value=Plan(None, {}, 7, 3, "m")):
                self.say(client, caps["context"], "something new")
            with patch("apps.assistant.provider.plan", side_effect=RuntimeError), self.assertRaises(RuntimeError):
                self.say(client, caps["context"], "something new")
            self.say(client, caps["context"], "hi")
            self.say(client, caps["context"], choice="forged")
        runs = AIToolExecution.objects.order_by("pk")
        self.assertEqual([run.outcome for run in runs], ["provider_error", "unsupported", "error", "success", "context_expired"])
        self.assertEqual([run.outcome for run in AIAuditLog.objects.order_by("pk")], [run.outcome for run in runs])
        self.assertEqual((runs[1].input_tokens, runs[1].output_tokens, runs[1].provider), (7, 3, "openai"))

    def test_rate_limit_and_budget(self):
        client, caps = self.start(self.member)
        with override_settings(PULSE_AI_MONTHLY_BUDGET=0, **PROVIDER), patch("apps.assistant.provider.plan") as call:
            self.assertIn("budget", self.say(client, caps["context"], "something new").data["message"])
            self.assertIn("No pending tasks", self.say(client, caps["context"], "Show my pending tasks").data["message"])
        call.assert_not_called()
        for _ in range(8):
            self.assertEqual(self.say(client, caps["context"], "hi").status_code, 200)
        self.assertEqual(self.say(client, caps["context"], "hi").status_code, 429)

    def test_spending_uses_configured_prices_for_this_month(self):
        from decimal import Decimal
        from apps.assistant.limits import spent
        common = {"company_id": self.company.pk, "user_id": 1, "membership_id": 1, "input_tokens": 1_000_000, "output_tokens": 1_000_000}
        AIToolExecution.objects.create(request_id="11111111-1111-4111-8111-111111111111", **common)
        old = AIToolExecution.objects.create(request_id="22222222-2222-4222-8222-222222222222", **common)
        AIToolExecution.objects.filter(pk=old.pk).update(created=timezone.now().replace(day=1) - timedelta(days=2))
        with override_settings(PULSE_AI_INPUT_PRICE=Decimal("0.10"), PULSE_AI_OUTPUT_PRICE=Decimal("0.50")):
            self.assertEqual(spent(self.company.pk), Decimal("0.60"))

    def test_retention_removes_only_old_rows(self):
        self.ask(self.member, "hi")
        self.ask(self.member, "hi")
        old, kept = AIToolExecution.objects.order_by("pk")
        AIToolExecution.objects.filter(pk=old.pk).update(created=timezone.now() - timedelta(days=32))
        AIToolExecution.objects.filter(pk=kept.pk).update(created=timezone.now() - timedelta(days=30, hours=23))
        purge_assistant_records()
        self.assertEqual(list(AIToolExecution.objects.values_list("pk", flat=True)), [kept.pk])
        self.assertEqual(AIAuditLog.objects.count(), 2)
        AIAuditLog.objects.update(created=timezone.now() - timedelta(days=91))
        purge_assistant_records()
        self.assertEqual(AIAuditLog.objects.count(), 0)


class PeriodTests(SimpleTestCase):
    def test_periods(self):
        today = date(2026, 12, 28)  # Monday
        self.assertEqual(resolve("this_week", today), (today, date(2027, 1, 3)))
        self.assertEqual(resolve("last_week", today), (date(2026, 12, 21), date(2026, 12, 27)))
        self.assertEqual(resolve("next_month", today), (date(2027, 1, 1), date(2027, 1, 31)))
        self.assertEqual(resolve("last_month", date(2028, 3, 31)), (date(2028, 2, 1), date(2028, 2, 29)))
        self.assertEqual(resolve("yesterday", date(2027, 1, 1)), (date(2026, 12, 31),) * 2)

    def test_arguments(self):
        single = PeriodArgs(data={"start": "2026-12-28"})
        self.assertTrue(single.is_valid())
        self.assertEqual(single.validated_data["end"], date(2026, 12, 28))
        for data in ({"period": "today", "start": "2026-12-28"}, {"period": "custom"}, {"start": "2026-12-28", "end": "2026-12-01"}):
            self.assertFalse(PeriodArgs(data=data).is_valid())


class TodayTests(AssistantCase):
    def test_today_uses_company_timezone(self):
        """20:00 UTC on the 28th is already the 29th in Asia/Kolkata."""
        grant(self.member, "tasks.view_own")
        project = make_project(self.company, self.member, code="TZ")
        make_task(project, self.member, title="Local today", due_date=date(2026, 12, 29))
        make_task(project, self.member, title="Server today", due_date=date(2026, 12, 28))
        with patch("django.utils.timezone.now", return_value=datetime(2026, 12, 28, 20, tzinfo=utc.utc)):
            turn = self.ask(self.member, "What are my tasks today?")
        self.assertEqual([row["title"] for row in self.rows(turn)], ["Local today"])
