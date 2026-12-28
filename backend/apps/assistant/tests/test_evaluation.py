from io import StringIO
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, override_settings

from apps.assistant.management.commands.assistant_eval import everything, questions, same
from apps.assistant.privacy import _SLOT
from apps.assistant.provider import Plan

from .support import PROVIDER


class EvaluationTests(SimpleTestCase):
    def test_every_expected_answer_is_a_real_tool_with_valid_arguments(self):
        tools, rows = everything(), list(questions())
        self.assertGreaterEqual(len(rows), 200)
        self.assertEqual(len({question for question, *_ in rows}), len(rows))
        self.assertEqual({tool for _, tool, _ in rows if tool}, set(tools))
        for question, tool, args in rows:
            if tool:
                with self.subTest(question):
                    self.assertLessEqual(set(args), set(tools[tool].args().fields))
                    values = {key: _SLOT.sub("2026-01-31", value) if key in ("start", "end") else value for key, value in args.items()}
                    form = tools[tool].args(data=values)
                    self.assertTrue(form.is_valid(), form.errors)
                    self.assertTrue(all(slot in question for value in args.values() if isinstance(value, str) for slot in _SLOT.findall(value)))

    def test_nothing_is_sent_without_send(self):
        with patch("apps.assistant.provider._post", side_effect=AssertionError("sent")):
            out = StringIO()
            call_command("assistant_eval", stdout=out)
            self.assertIn("Nothing was sent", out.getvalue())
            with override_settings(PULSE_AI_PROVIDER=""), self.assertRaises(CommandError):
                call_command("assistant_eval", send=True, stdout=out)

    def test_score(self):
        out = StringIO()
        with override_settings(**PROVIDER), patch("apps.assistant.provider.plan", return_value=Plan("pm.my_tasks", {"bucket": "all"}, 10, 5, "m")):
            call_command("assistant_eval", send=True, limit=4, stdout=out)
        self.assertIn("3 of 4 right (75.0%", out.getvalue())

    def test_equivalent_options_are_equal(self):
        self.assertTrue(same({"bucket": "open", "period": "today"}, {"period": "today"}))
        self.assertTrue(same({"start": "[DATE_1]", "period": "custom"}, {"start": "[DATE_1]"}))
        self.assertFalse(same({"bucket": "open"}, {}))
        self.assertFalse(same({"bucket": "overdue", "period": "today"}, {"period": "today"}))
