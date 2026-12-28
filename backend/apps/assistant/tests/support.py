"""Shared fixtures: real records and the real endpoints, with a stand-in for the AI provider only."""
from unittest.mock import patch

from django.test import TestCase
from django.test.utils import override_settings
from rest_framework.test import APIClient

from apps.assistant.provider import Plan
from pulse_plugin_project_management.tests.support import (
    enable_project_management, make_company, make_membership, make_user,
)

URL = "/api/assistant/"
PROVIDER = {"PULSE_AI_PROVIDER": "openai", "PULSE_AI_MODEL": "test-model", "PULSE_AI_API_KEY": "test-key"}


class AssistantMixin:
    """Switches the assistant on for self.company and talks to it over HTTP."""

    def switch_on(self, *companies, **extra):
        options = {
            "PULSE_AI_ENABLED": True, "PULSE_AI_COMPANIES": [company.pk for company in companies], "PULSE_AI_USERS": [],
            "PULSE_AI_WRITES": False, "PULSE_AI_DISABLED_TOOLS": [], "PULSE_AI_PROVIDER": "", "PULSE_AI_MODEL": "",
            "PULSE_AI_API_KEY": "", **extra,
        }
        override = override_settings(**options)
        override.enable()
        self.addCleanup(override.disable)

    def client_for(self, membership):
        client = APIClient()
        client.force_authenticate(membership.user, token={"company_id": membership.company_id, "membership_id": membership.pk})
        return client

    def start(self, membership):
        """(client, capabilities) for a new conversation."""
        client = self.client_for(membership)
        return client, client.get(URL + "capabilities/").data

    def say(self, client, context, text=None, choice=None):
        body = {"context": context, **({"text": text} if text is not None else {"choice": choice})}
        return client.post(URL + "messages/", body, format="json")

    def ask(self, membership, text):
        client, caps = self.start(membership)
        response = self.say(client, caps["context"], text)
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def run_tool(self, membership, tool, **args):
        """Run a tool the way the model would select it."""
        with override_settings(**PROVIDER), patch("apps.assistant.provider.plan", return_value=Plan(tool, args, 10, 5, "test-model")):
            return self.ask(membership, "a free text question")

    def rows(self, turn):
        return next(card["rows"] for card in turn["cards"] if card["kind"] == "list")

    def total(self, turn):
        return next(card["total"] for card in turn["cards"] if card["kind"] == "list")


class AssistantCase(AssistantMixin, TestCase):
    def setUp(self):
        self.company = make_company("Assist Co")
        enable_project_management(self.company)
        self.member = make_membership(make_user("asha@assist.test"), self.company)
        self.switch_on(self.company)
