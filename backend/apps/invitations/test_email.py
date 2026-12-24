from types import SimpleNamespace

from django.core import mail
from django.test import SimpleTestCase, override_settings

from apps.invitations.integrations import send_invitation_email


class InvitationEmailTests(SimpleTestCase):
    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        FRONTEND_URL="http://localhost:5173",
    )
    def test_invitation_contains_copyable_direct_url_without_clickable_links(self):
        invitation = SimpleNamespace(
            email="invitee@example.com",
            company=SimpleNamespace(name="Example Company"),
        )

        send_invitation_email(invitation, "example-token")

        message = mail.outbox[-1]
        url = "http://localhost:5173/accept-invitation?token=example-token"
        self.assertIn(url, message.body)
        self.assertIn(url, message.alternatives[0][0])
        self.assertNotIn("<a ", message.alternatives[0][0])
        self.assertIn("copy", message.body.lower())
