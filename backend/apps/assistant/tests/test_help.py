import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from apps.assistant import help as guidance
from apps.assistant.registry import catalog
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.memberships.models import MembershipRole
from pulse_plugin_project_management.tests.support import disable_project_management, grant

from .support import AssistantCase

SOURCE = Path(settings.BASE_DIR).parent / "frontend" / "src"


class SourceTests(SimpleTestCase):
    """Guidance must match the screens. These fail when a button or page is renamed."""

    def test_article_labels_exist_in_source(self):
        for article in catalog().articles:
            self.assertTrue(article.labels, article.id)
            for path, labels in article.labels.items():
                text = (SOURCE / path).read_text(encoding="utf-8")
                for label in labels:
                    with self.subTest(article=article.id, label=label):
                        self.assertIn(label, text)
                        self.assertIn(label, " ".join(article.steps))

    def test_pages_match_the_navigation(self):
        text = (SOURCE / "app/navigation/access.ts").read_text(encoding="utf-8")
        listed = {row[0]: (row[1], row[2] or "") for row in re.findall(
            r'\{ id: "([^"]+)", label: "([^"]+)", path: "[^"]+",(?: module: "([^"]+)")?', text)}
        self.assertEqual(listed, dict(catalog().pages))
        for article in catalog().articles:
            self.assertIn(article.page, listed)

    def test_permissions_exist(self):
        from apps.authorization.catalog import CORE_PERMISSION_CATEGORY_BY_CODENAME
        known = set(CORE_PERMISSION_CATEGORY_BY_CODENAME) | {
            item.codename for plugin in settings.PULSE_PLUGIN_REGISTRY.get_all_plugins() for item in plugin.permissions}
        used = {code for item in catalog().articles for code in (*item.all_of, *item.any_of)}
        used |= {code for tool in catalog().tools.values() for code in tool.any_of}
        self.assertEqual(used - known, set())


class HelpTests(AssistantCase):
    def allow(self, *codenames):
        role, _ = CompanyRole.objects.get_or_create(company=self.company, slug="core", defaults={"name": "Core"})
        MembershipRole.objects.get_or_create(membership=self.member, role=role)
        for codename in codenames:
            permission, _ = Permission.objects.get_or_create(codename=codename, defaults={
                "name": codename, "module_key": "core", "source": Permission.Source.CORE, "is_active": True})
            RolePermission.objects.get_or_create(role=role, permission=permission)

    def test_invite_question_gives_steps_and_users_link(self):
        self.allow("users.view", "users.invite", "roles.view", "roles.assign")
        for text in ("How do I invite a user?", "invite john@example.com", "Please invite a new user"):
            card = self.ask(self.member, text)["cards"][0]
            self.assertEqual((card["kind"], card["page"]), ("steps", "users"))
            self.assertIn("“Send invitation”", card["steps"][-1])

    def test_article_hidden_without_permission(self):
        self.allow("users.view")
        turn = self.ask(self.member, "How do I invite a user?")
        self.assertIn("doesn’t include this", turn["message"])
        self.assertNotIn("Send invitation", str(turn))

    def test_questions_find_the_right_article(self):
        grant(self.member, "tasks.view_own")
        article = lambda text: getattr(guidance.find_article(self.ctx(), text), "id", None)
        for text, expected in (
            ("how do i create a role", "create-role"), ("how to change permissions", "create-role"),
            ("how do i create a project", "create-project"), ("how do i assign a task", "create-task"),
            ("how do i submit my work", "submit-work"), ("how do i review a submission", "review-work"),
            ("how can i change the due date", "reassign-task"), ("where do i change the company timezone", "company-settings"),
            ("how do i install a module", "install-module"), ("how do i make tea", None), ("how do i apply for leave", None),
        ):
            self.assertEqual(article(text), expected, text)

    def ctx(self):
        from types import SimpleNamespace
        from apps.assistant.context import build_ctx
        return build_ctx(SimpleNamespace(user=self.member.user, auth={"company_id": self.company.pk, "membership_id": self.member.pk}))

    def test_open_page(self):
        turn = self.ask(self.member, "Open my tasks")
        self.assertEqual(turn["cards"], [{"kind": "steps", "title": "My Tasks", "steps": [], "page": "my-tasks"}])
        self.assertEqual(self.ask(self.member, "go to the billing page")["cards"][0]["page"], "billing")
        disable_project_management(self.company)
        self.assertEqual(self.ask(self.member, "Open my tasks")["cards"], [])
