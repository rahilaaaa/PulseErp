from unittest import mock

from django.contrib.auth.models import Group
from django.core import mail
from django.db import transaction
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole

from ..models import EmailOutbox, Notification, NotificationPreference
from ..services import notify, users_with_permission


API = "/api/notifications/"


def make_company(name):
    return Company.objects.create(
        name=name, industry="Technology", business_email=f"{name.lower()}@example.com",
        phone="1234567890", address_line_1="Street", city="City", state="State",
        postal_code="12345", country="India", status=Company.Status.ACTIVE,
    )


def make_user(email, **extra):
    return User.objects.create_user(email=email, password="TestPassword123!", first_name=email.split("@")[0], **extra)


def make_member(user, company, role=CompanyMembership.Role.MEMBER, status=CompanyMembership.Status.ACTIVE):
    return CompanyMembership.objects.create(user=user, company=company, role=role, status=status)


def grant(membership, *codenames):
    role = CompanyRole.objects.create(
        company=membership.company, name=f"Role {membership.pk}", slug=f"role-{membership.pk}",
    )
    for codename in codenames:
        permission, _ = Permission.objects.get_or_create(
            codename=codename, defaults={"name": codename, "module_key": "core", "is_active": True},
        )
        RolePermission.objects.create(role=role, permission=permission)
    MembershipRole.objects.create(membership=membership, role=role)


class NotificationTestCase(TestCase):
    def setUp(self):
        self.company = make_company("Acme")
        self.other = make_company("Other")
        self.alice = make_user("alice@example.com")
        self.bob = make_user("bob@example.com")
        self.alice_membership = make_member(self.alice, self.company)
        make_member(self.alice, self.other)
        make_member(self.bob, self.company)
        self.client = APIClient()

    def act_as(self, user, company):
        self.client.force_authenticate(user=user, token={"company_id": company.id})

    def send(self, company, recipients, event="modules.changed", **extra):
        with self.captureOnCommitCallbacks(execute=True):
            return notify(event_type=event, company=company, recipients=recipients, title="Hello", **extra)


class FeedScopeTests(NotificationTestCase):
    def test_feed_only_shows_active_company(self):
        self.send(self.company, [self.alice])
        self.send(self.other, [self.alice])

        self.act_as(self.alice, self.company)
        response = self.client.get(API)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(self.client.get(f"{API}unread-count/").data["count"], 1)

    def test_cannot_read_or_mark_other_company_notification(self):
        [foreign] = self.send(self.other, [self.alice])

        self.act_as(self.alice, self.company)

        self.assertEqual(self.client.post(f"{API}{foreign.id}/read/").status_code, 404)
        self.client.post(f"{API}read-all/", {}, format="json")
        foreign.refresh_from_db()
        self.assertFalse(foreign.is_read)

    def test_cannot_touch_another_users_notification(self):
        [bobs] = self.send(self.company, [self.bob])

        self.act_as(self.alice, self.company)

        self.assertEqual(self.client.post(f"{API}{bobs.id}/read/").status_code, 404)

    def test_suspended_membership_has_no_feed(self):
        self.alice_membership.status = CompanyMembership.Status.SUSPENDED
        self.alice_membership.save()
        self.act_as(self.alice, self.company)

        self.assertEqual(self.client.get(API).status_code, 403)

    def test_platform_feed_requires_platform_admin(self):
        self.act_as(self.alice, self.company)
        self.assertEqual(self.client.get(f"{API}?scope=platform").status_code, 403)

        admin = make_user("ops@example.com")
        admin.groups.add(Group.objects.create(name="Platform Admin"))
        self.send(None, [admin], event="platform.company_registered")
        self.client.force_authenticate(user=admin, token={})

        response = self.client.get(f"{API}?scope=platform")
        self.assertEqual(len(response.data["results"]), 1)

    def test_platform_events_never_carry_a_company(self):
        with self.assertRaises(ValueError):
            notify(event_type="platform.company_registered", company=self.company, recipients=[self.alice], title="x")
        with self.assertRaises(ValueError):
            notify(event_type="modules.changed", company=None, recipients=[self.alice], title="x")


class ReadStateTests(NotificationTestCase):
    def test_mark_read_and_unread(self):
        [item] = self.send(self.company, [self.alice])
        self.act_as(self.alice, self.company)

        self.assertTrue(self.client.post(f"{API}{item.id}/read/").data["is_read"])
        self.assertEqual(self.client.get(f"{API}unread-count/").data["count"], 0)
        self.assertFalse(self.client.post(f"{API}{item.id}/unread/").data["is_read"])

    def test_mark_all_read_leaves_newer_items(self):
        [first] = self.send(self.company, [self.alice])
        [newer] = self.send(self.company, [self.alice])
        self.act_as(self.alice, self.company)

        response = self.client.post(f"{API}read-all/", {"up_to_id": first.id}, format="json")

        self.assertEqual(response.data["updated"], 1)
        newer.refresh_from_db()
        self.assertFalse(newer.is_read)

    def test_unread_filter(self):
        [item, _] = [*self.send(self.company, [self.alice]), *self.send(self.company, [self.alice])]
        item.is_read = True
        item.save()
        self.act_as(self.alice, self.company)

        self.assertEqual(len(self.client.get(f"{API}?unread=true").data["results"]), 1)

    def test_feed_returns_everything_unless_limited(self):
        sent = [self.send(self.company, [self.alice])[0].pk for _ in range(12)]
        self.act_as(self.alice, self.company)

        ids = lambda query="": [row["id"] for row in self.client.get(API + query).data["results"]]
        self.assertEqual(ids(), sent[::-1])
        self.assertEqual(ids("?limit=10"), sent[:1:-1])
        for bad in ("0", "x", "101"):
            self.assertEqual(self.client.get(f"{API}?limit={bad}").status_code, 400, bad)


class NotifyTests(NotificationTestCase):
    def test_actor_is_not_notified(self):
        created = self.send(self.company, [self.alice, self.bob], actor=self.alice)
        self.assertEqual([n.recipient for n in created], [self.bob])

    def test_rollback_creates_nothing(self):
        with mock.patch("apps.notifications.services._after_commit"):
            try:
                with transaction.atomic():
                    notify(event_type="modules.changed", company=self.company, recipients=[self.alice], title="x")
                    raise RuntimeError
            except RuntimeError:
                pass
        self.assertFalse(Notification.objects.exists())

    def test_dedupe_key_sends_once(self):
        self.send(self.company, [self.alice], dedupe_key="evt-1")
        self.send(self.company, [self.alice], dedupe_key="evt-1")
        self.assertEqual(Notification.objects.count(), 1)

    @mock.patch("apps.notifications.email_outbox.kick")
    @mock.patch("apps.notifications.realtime.push_created")
    def test_dispatch_waits_for_commit_and_pushes_before_email(self, push, email):
        dispatch = mock.Mock()
        dispatch.attach_mock(push, "push")
        dispatch.attach_mock(email, "email")

        with self.captureOnCommitCallbacks(execute=True):
            with transaction.atomic():
                created = notify(
                    event_type="users.membership_status", company=self.company,
                    recipients=[self.alice], title="Membership changed", link="/dashboard",
                )
            self.assertEqual(dispatch.mock_calls, [])

        self.assertEqual(len(created), 1)
        self.assertEqual(dispatch.mock_calls, [mock.call.push(created), mock.call.email()])
        queued = EmailOutbox.objects.get(recipient=self.alice)
        self.assertEqual((queued.title, queued.link), ("Membership changed", "/dashboard"))

    @mock.patch("apps.notifications.email_outbox.kick")
    @mock.patch("apps.notifications.realtime.push_created")
    def test_rollback_discards_dispatch_callback(self, push, email):
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            with self.assertRaisesMessage(RuntimeError, "rollback notification"):
                with transaction.atomic():
                    notify(
                        event_type="users.membership_status", company=self.company,
                        recipients=[self.alice], title="Membership changed",
                    )
                    raise RuntimeError("rollback notification")

        self.assertEqual(callbacks, [])
        self.assertFalse(Notification.objects.exists())
        self.assertFalse(EmailOutbox.objects.exists())
        push.assert_not_called()
        email.assert_not_called()

    def test_in_app_opt_out_is_respected(self):
        NotificationPreference.objects.create(user=self.alice, event_type="modules.changed", in_app=False)
        self.assertEqual(self.send(self.company, [self.alice, self.bob])[0].recipient, self.bob)

    def test_mandatory_event_ignores_in_app_opt_out(self):
        NotificationPreference.objects.create(user=self.alice, event_type="users.roles_changed", in_app=False)
        self.assertEqual(len(self.send(self.company, [self.alice], event="users.roles_changed")), 1)

    def test_email_follows_defaults_and_preferences(self):
        self.send(self.company, [self.alice], event="modules.changed")
        self.assertEqual(len(mail.outbox), 0)  # FYI: email off by default

        NotificationPreference.objects.create(user=self.alice, event_type="modules.changed", email=True)
        self.send(self.company, [self.alice], event="modules.changed", link="/modules")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/modules", mail.outbox[0].body)


class RecipientTests(NotificationTestCase):
    def test_users_with_permission(self):
        carol = make_user("carol@example.com")
        make_member(carol, self.company, role=CompanyMembership.Role.OWNER)
        # billing.manage is registered by the authorization migration; reuse that row.
        Permission.objects.get_or_create(codename="billing.manage", defaults={"name": "x", "module_key": "core", "is_active": True})
        grant(self.alice_membership, "billing.manage")
        # Same permission in another company must not count.
        grant(CompanyMembership.objects.get(user=self.bob, company=self.company))
        dave = make_user("dave@example.com")
        grant(make_member(dave, self.other), "billing.manage")
        erin = make_user("erin@example.com")
        grant(make_member(erin, self.company, status=CompanyMembership.Status.SUSPENDED), "billing.manage")

        users = users_with_permission(self.company, "billing.manage")

        self.assertCountEqual(users, [self.alice, carol])


class PreferenceApiTests(NotificationTestCase):
    def test_members_without_preference_permission_are_refused(self):
        grant(self.alice_membership, "modules.configure")
        self.act_as(self.alice, self.company)

        self.assertEqual(self.client.get(f"{API}preferences/").status_code, 403)
        self.assertEqual(self.client.put(f"{API}preferences/", [], format="json").status_code, 403)

    def test_lists_only_relevant_events_and_saves_globally(self):
        grant(self.alice_membership, "modules.configure", "notifications.preferences.manage")
        self.act_as(self.alice, self.company)

        keys = [item["event_type"] for item in self.client.get(f"{API}preferences/").data]
        self.assertIn("modules.changed", keys)
        self.assertIn("users.roles_changed", keys)
        self.assertNotIn("billing.problem", keys)
        self.assertNotIn("platform.webhook_failed", keys)

        response = self.client.put(f"{API}preferences/", [
            {"event_type": "modules.changed", "in_app": False, "email": True},
            {"event_type": "users.roles_changed", "in_app": False, "email": True},
        ], format="json")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(NotificationPreference.objects.get(event_type="modules.changed").in_app)
        # Mandatory events stay on in-app.
        self.assertTrue(NotificationPreference.objects.get(event_type="users.roles_changed").in_app)


class MembershipFilterTests(NotificationTestCase):
    def test_no_in_app_row_for_non_members_or_suspended_members(self):
        outsider = make_user("outsider@example.com")
        self.alice_membership.status = CompanyMembership.Status.SUSPENDED
        self.alice_membership.save()

        created = self.send(self.company, [self.alice, self.bob, outsider])

        self.assertEqual([n.recipient for n in created], [self.bob])

    def test_suspended_member_still_gets_mandatory_email(self):
        self.alice_membership.status = CompanyMembership.Status.SUSPENDED
        self.alice_membership.save()

        created = self.send(self.company, [self.alice], event="users.membership_status")

        self.assertEqual(created, [])
        self.assertEqual(mail.outbox[0].to, ["alice@example.com"])


# ---- WebSocket ---------------------------------------------------------

from asgiref.sync import async_to_sync, sync_to_async  # noqa: E402
from channels.testing import WebsocketCommunicator  # noqa: E402
from django.test import TransactionTestCase  # noqa: E402

from config.asgi import application  # noqa: E402


class WebSocketTests(TransactionTestCase):
    def setUp(self):
        self.company = make_company("Acme")
        self.other = make_company("Other")
        self.alice = make_user("alice@example.com")
        self.membership = make_member(self.alice, self.company)
        make_member(self.alice, self.other)
        self.client = APIClient()

    def ticket(self, company):
        self.client.force_authenticate(user=self.alice, token={"company_id": company.id})
        response = self.client.post(f"{API}ws-ticket/")
        self.assertEqual(response.status_code, 200)
        return response.data["ticket"]

    def connect(self, ticket):
        return WebsocketCommunicator(
            application, f"/ws/notifications/?ticket={ticket}",
            headers=[(b"origin", b"http://localhost:5173")],
        )

    def send(self, company):
        # Outside a transaction on_commit runs immediately.
        notify(event_type="modules.changed", company=company, recipients=[self.alice], title=f"Hi {company.name}")

    def test_receives_only_active_company_pushes(self):
        ticket = self.ticket(self.company)

        async def scenario():
            ws = self.connect(ticket)
            connected, _ = await ws.connect()
            self.assertTrue(connected)
            await sync_to_async(self.send)(self.other)
            await sync_to_async(self.send)(self.company)
            message = await ws.receive_json_from(timeout=3)
            self.assertEqual(message["type"], "notification.created")
            self.assertEqual(message["notification"]["title"], "Hi Acme")
            self.assertTrue(await ws.receive_nothing(timeout=0.3))
            await ws.disconnect()

        async_to_sync(scenario)()

    def test_bad_ticket_is_rejected(self):
        async def scenario():
            ws = self.connect("forged")
            connected, code = await ws.connect()
            self.assertFalse(connected)
            self.assertEqual(code, 4401)

        async_to_sync(scenario)()

    def test_suspended_member_is_rejected(self):
        ticket = self.ticket(self.company)
        self.membership.status = CompanyMembership.Status.SUSPENDED
        self.membership.save()

        async def scenario():
            connected, code = await self.connect(ticket).connect()
            self.assertFalse(connected)
            self.assertEqual(code, 4403)

        async_to_sync(scenario)()
