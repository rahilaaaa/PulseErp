
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import SocialAccount
from apps.accounts.services.google_account import (
    GoogleAccountInactive,
    GoogleAccountLinkRequired,
    get_or_create_google_user,
)
from apps.accounts.integrations.google_auth import (
    InvalidGoogleToken,
    verify_google_credential,
)


User = get_user_model()


class GoogleAccountServiceTests(TestCase):
    def setUp(self):
        self.payload = {
            "sub": "google-user-123",
            "email": "newuser@example.com",
            "email_verified": True,
            "given_name": "Rahila",
            "family_name": "MK",
        }

    def test_creates_new_google_user(self):
        user = get_or_create_google_user(self.payload)

        self.assertEqual(user.email, "newuser@example.com")
        self.assertEqual(user.first_name, "Rahila")
        self.assertEqual(user.last_name, "MK")
        self.assertTrue(user.is_active)
        self.assertIsNotNone(user.email_verified_at)
        self.assertFalse(user.has_usable_password())

        self.assertTrue(
            SocialAccount.objects.filter(
                user=user,
                provider=SocialAccount.Provider.GOOGLE,
                provider_user_id="google-user-123",
            ).exists()
        )

    def test_normalizes_email(self):
        payload = {
            **self.payload,
            "email": "  NEWUSER@EXAMPLE.COM  ",
        }

        user = get_or_create_google_user(payload)

        self.assertEqual(user.email, "newuser@example.com")

    def test_returns_existing_linked_user(self):
        user = User.objects.create_user(
            email="existing@example.com",
            password="StrongPassword123!",
        )

        SocialAccount.objects.create(
            user=user,
            provider=SocialAccount.Provider.GOOGLE,
            provider_user_id="google-user-123",
        )

        result = get_or_create_google_user({
            **self.payload,
            "email": "different@example.com",
        })

        self.assertEqual(result.pk, user.pk)
        self.assertEqual(User.objects.count(), 1)

    def test_rejects_inactive_linked_user(self):
        user = User.objects.create_user(
            email="inactive@example.com",
            password="StrongPassword123!",
            is_active=False,
        )

        SocialAccount.objects.create(
            user=user,
            provider=SocialAccount.Provider.GOOGLE,
            provider_user_id="google-user-123",
        )

        with self.assertRaises(GoogleAccountInactive):
            get_or_create_google_user(self.payload)

    def test_does_not_automatically_link_existing_email(self):
        existing_user = User.objects.create_user(
            email="newuser@example.com",
            password="StrongPassword123!",
        )

        with self.assertRaises(GoogleAccountLinkRequired):
            get_or_create_google_user(self.payload)

        self.assertFalse(
            SocialAccount.objects.filter(user=existing_user).exists()
        )
        self.assertEqual(User.objects.count(), 1)

    def test_creates_verified_email_timestamp(self):
        user = get_or_create_google_user(self.payload)

        self.assertLessEqual(
            user.email_verified_at,
            timezone.now(),
        )


@override_settings(GOOGLE_CLIENT_ID="test-google-client-id")
class GoogleCredentialVerificationTests(TestCase):

    @patch(
        "apps.accounts.integrations.google_auth.id_token.verify_oauth2_token"
    )
    def test_accepts_valid_google_credential(self, mock_verify):
        payload = {
            "sub": "google-user-123",
            "email": "user@example.com",
            "email_verified": True,
            "iss": "https://accounts.google.com",
        }
        mock_verify.return_value = payload

        result = verify_google_credential("valid-google-token")

        self.assertEqual(result, payload)
        mock_verify.assert_called_once()

    @patch(
        "apps.accounts.integrations.google_auth.id_token.verify_oauth2_token"
    )
    def test_rejects_invalid_token(self, mock_verify):
        mock_verify.side_effect = ValueError("Invalid token")

        with self.assertRaises(InvalidGoogleToken):
            verify_google_credential("invalid-token")

    @patch(
        "apps.accounts.integrations.google_auth.id_token.verify_oauth2_token"
    )
    def test_rejects_unverified_email(self, mock_verify):
        mock_verify.return_value = {
            "sub": "google-user-123",
            "email": "user@example.com",
            "email_verified": False,
            "iss": "https://accounts.google.com",
        }

        with self.assertRaises(InvalidGoogleToken):
            verify_google_credential("test-token")

    @patch(
        "apps.accounts.integrations.google_auth.id_token.verify_oauth2_token"
    )
    def test_rejects_invalid_issuer(self, mock_verify):
        mock_verify.return_value = {
            "sub": "google-user-123",
            "email": "user@example.com",
            "email_verified": True,
            "iss": "https://attacker.example.com",
        }

        with self.assertRaises(InvalidGoogleToken):
            verify_google_credential("test-token")

    @patch(
        "apps.accounts.integrations.google_auth.id_token.verify_oauth2_token"
    )
    def test_rejects_missing_subject(self, mock_verify):
        mock_verify.return_value = {
            "email": "user@example.com",
            "email_verified": True,
            "iss": "accounts.google.com",
        }

        with self.assertRaises(InvalidGoogleToken):
            verify_google_credential("test-token")

    def test_rejects_empty_credential(self):
        with self.assertRaises(InvalidGoogleToken):
            verify_google_credential("")

    @override_settings(GOOGLE_CLIENT_ID="")
    def test_rejects_missing_google_client_id(self):
        with self.assertRaises(ImproperlyConfigured):
            verify_google_credential("test-token")
