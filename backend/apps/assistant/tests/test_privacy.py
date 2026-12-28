import io
import json
from datetime import date, datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase
from django.test.utils import override_settings

from apps.assistant import privacy, provider
from apps.assistant.context import Ctx
from apps.assistant.provider import Plan, ProviderError
from pulse_plugin_hrms.models import Employee
from pulse_plugin_project_management.tests.support import grant, make_project, make_task

from .support import PROVIDER, AssistantCase

TOOLS = [{"name": "pm.my_tasks", "description": "d", "parameters": {"type": "object"}}]


def reply(*calls, status="completed"):
    return {"status": status, "usage": {"input_tokens": 11, "output_tokens": 4},
            "output": [{"type": "reasoning"}] + [{"type": "function_call", "name": name, "arguments": json.dumps(args)} for name, args in calls]}


class MaskTests(AssistantCase):
    def setUp(self):
        super().setUp()
        self.member.user.first_name, self.member.user.last_name = "Asha", "Nair"
        self.member.user.save()
        grant(self.member, "tasks.view_own")
        self.project = make_project(self.company, self.member, code="WEB", name="Website Redesign")
        make_task(self.project, self.member, title="Fix login page")
        Employee.objects.create(company=self.company, employee_number="E1", first_name="Will", last_name="D'Souza", joining_date=date(2025, 1, 1))

    def ctx(self, modules=("project_management", "hrms")):
        return Ctx(self.member.user, self.company, self.member, frozenset(), frozenset(modules),
                   datetime(2026, 12, 28, 10, tzinfo=ZoneInfo("Asia/Kolkata")))

    def mask(self, text):
        return privacy.mask(self.ctx(), text)

    def test_names(self):
        self.assertEqual(self.mask("What is overdue in Website Redesign?"), ("What is overdue in [PROJECT_1]?", {"[PROJECT_1]": "Website Redesign"}))
        self.assertEqual(self.mask("overdue in website")[0], "overdue in [PROJECT_1]")
        self.assertEqual(self.mask("Show Will's attendance")[0], "Show [PERSON_1]'s attendance")
        self.assertEqual(self.mask("Asha Nair and will d'souza")[0], "[PERSON_1] and [PERSON_2]")
        self.assertEqual(self.mask("status of fix login page")[0], "status of [TASK_1]")
        self.assertEqual(self.mask("tasks at Assist Co")[0], "tasks at [COMPANY_1]")

    def test_ordinary_words_stay_readable(self):
        make_project(self.company, self.member, code="REV", name="Review")
        text = "show my pending review tasks for this week"
        self.assertEqual(self.mask(text), (text, {}))

    def test_dates_become_iso(self):
        for text, value in (("due 2026-12-31", "2026-12-31"), ("due 31/12/2026", "2026-12-31"), ("due 5 Jan 2027", "2027-01-05"),
                            ("due Dec 31", "2026-12-31"), ("due 3rd of March", "2026-03-03"), ("due May 4, 2027", "2027-05-04")):
            self.assertEqual(self.mask(text), ("due [DATE_1]", {"[DATE_1]": value}), text)
        self.assertEqual(self.mask("due 45/13/2026")[0], "due [NUMBER_1]/[NUMBER_2]/[NUMBER_3]")

    def test_codes_numbers_emails_links(self):
        masked, slots = self.mask("TSK-000123 for a.b@x.com see https://x.com/9 call 98765 43210")
        self.assertEqual(masked, "[CODE_1] for [EMAIL_1] see [LINK_1] call [NUMBER_1] [NUMBER_2]")
        self.assertEqual(slots["[CODE_1]"], "TSK-000123")

    def test_user_cannot_type_a_placeholder(self):
        self.assertEqual(self.mask("[PROJECT_1] tasks")[0].count("["), 1)
        self.assertNotIn("[PROJECT_1]", self.mask("[PROJECT_1] tasks")[1])

    def test_unmask(self):
        self.assertEqual(privacy.unmask({"project": "[PROJECT_1]", "x": True}, {"[PROJECT_1]": "Web"}), {"project": "Web", "x": True})
        with self.assertRaises(ValueError):
            privacy.unmask({"project": "[PROJECT_2]"}, {"[PROJECT_1]": "Web"})

    def test_other_company_names_are_not_looked_up(self):
        from pulse_plugin_project_management.tests.support import make_company, make_membership, make_user
        other = make_company("Rival")
        make_project(other, make_membership(make_user("zed@rival.test"), other), code="ZZ", name="Zephyr")
        self.assertEqual(self.mask("zephyr tasks")[1], {})

    @override_settings(**PROVIDER)
    def test_outgoing_body_has_no_secrets(self):
        sent = []

        def fake(request, timeout):
            sent.append((request.data.decode(), dict(request.header_items())))
            return io.BytesIO(json.dumps(reply(("pm__my_tasks", {"project": "[PROJECT_1]", "bucket": "overdue"}))).encode())

        with patch("apps.assistant.provider.urlopen", side_effect=fake):
            turn = self.ask(self.member, "are asha nair (asha@assist.test, 98765) items for website redesign WEB-12 late since 5 Jan 2026")
        self.assertIn("overdue", turn["message"])
        body, _headers = sent[0]
        for secret in ("asha", "nair", "assist", "98765", "website", "redesign", "web-12", "2026", "jan", str(self.project.pk), "login", "test-key"):
            self.assertNotIn(secret, body.lower().replace("next_week", ""), secret)

    @override_settings(**PROVIDER)
    def test_masking_failure_sends_nothing(self):
        client, caps = self.start(self.member)
        with patch("apps.assistant.orchestrator.mask", side_effect=RuntimeError), patch("apps.assistant.provider.urlopen") as call:
            with self.assertRaises(RuntimeError):
                self.say(client, caps["context"], "secret question")
        call.assert_not_called()

    def test_no_provider_means_no_request(self):
        with patch("apps.assistant.provider.urlopen") as call:
            self.assertIn("didn’t recognise", self.ask(self.member, "anything on my plate")["message"])
        call.assert_not_called()


@override_settings(**PROVIDER)
class ProviderTests(SimpleTestCase):
    def plan(self, body, last=None):
        self.sent = None

        def fake(request, timeout):
            self.sent, self.timeout = json.loads(request.data), timeout
            return io.BytesIO(json.dumps(body).encode())

        with patch("apps.assistant.provider.urlopen", side_effect=fake):
            return provider.plan("question", TOOLS, last)

    def test_openai_request_and_reply(self):
        plan = self.plan(reply(("pm__my_tasks", {"bucket": "open", "project": None})), {"tool": "pm.my_tasks", "args": {}})
        self.assertEqual(plan, Plan("pm.my_tasks", {"bucket": "open"}, 11, 4, "test-model"))
        self.assertIs(self.sent["store"], False)
        self.assertIs(self.sent["parallel_tool_calls"], False)
        self.assertEqual((self.sent["reasoning"], self.timeout), ({"effort": "low"}, 7))
        self.assertTrue(self.sent["tools"][0]["strict"])
        self.assertEqual(self.sent["tools"][0]["name"], "pm__my_tasks")

    def test_unoffered_tool_or_cut_off_reply_is_refused(self):
        call = ("pm__my_tasks", {})
        for body in (reply(("pm__other", {})), reply(call, call), reply(call, status="incomplete"), reply(), reply(("pm__my_tasks", []))):
            self.assertIsNone(self.plan(body).tool)

    def test_failure_has_no_details(self):
        for error in (TimeoutError("question"), KeyError("question")):
            with patch("apps.assistant.provider.urlopen", side_effect=error), self.assertRaises(ProviderError) as caught:
                provider.plan("question", TOOLS)
            self.assertNotIn("question", str(caught.exception))
            self.assertIsNone(caught.exception.__cause__)

    @override_settings(PULSE_AI_PROVIDER="anthropic")
    def test_anthropic_request_and_reply(self):
        plan = self.plan({"stop_reason": "tool_use", "usage": {"input_tokens": 9, "output_tokens": 2},
                          "content": [{"type": "text", "text": "ok"}, {"type": "tool_use", "name": "pm__my_tasks", "input": {}}]})
        self.assertEqual(plan, Plan("pm.my_tasks", {}, 9, 2, "test-model"))
        self.assertIs(self.sent["tool_choice"]["disable_parallel_tool_use"], True)
        self.assertEqual(self.sent["tools"][0]["input_schema"], {"type": "object"})
