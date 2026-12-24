
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.utils import timezone
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import SocialAccount
from apps.accounts.integrations.google_auth import InvalidGoogleToken
from apps.accounts.services.google_account import (
    GoogleAccountInactive,
    GoogleAccountLinkRequired,
)


User = get_user_model()


class GoogleLoginAPITests(APITestCase):
    def setUp(self):
        self.url = reverse("accounts:google-login")
        self.payload = {
            "sub": "google-user-123",
            "email": "google@example.com",
            "email_verified": True,
            "given_name": "Google",
            "family_name": "User",
        }

    def post_google_login(self):
        return self.client.post(
            self.url,
            {"credential": "mock-google-credential"},
            format="json",
        )

    @patch(
        "apps.accounts.controllers.google_login.verify_google_credential"
    )
    def test_successful_login_creates_user_and_returns_tokens(
        self, mock_verify
    ):
        mock_verify.return_value = self.payload

        response = self.post_google_login()

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        user = User.objects.get(email="google@example.com")

        self.assertEqual(response.data["user"]["id"], user.id)
        self.assertEqual(response.data["user"]["email"], user.email)
        self.assertEqual(response.data["user"]["first_name"], "Google")
        self.assertTrue(response.data["user"]["email_verified"])
        self.assertTrue(response.data["access"])

        # Verify the access token is valid and belongs to this user.
        access_token = AccessToken(response.data["access"])
        self.assertEqual(access_token["user_id"], str(user.id))

        # Verify the Google identity was persisted.
        self.assertTrue(
            SocialAccount.objects.filter(
                user=user,
                provider=SocialAccount.Provider.GOOGLE,
                provider_user_id="google-user-123",
            ).exists()
        )

        # Verify refresh cookie security attributes.
        cookie = response.cookies["pulse_refresh"]

        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["path"], "/api/accounts/")
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertTrue(cookie.value)

    @patch(
        "apps.accounts.controllers.google_login.verify_google_credential"
    )
    def test_existing_linked_google_account_can_login(
        self, mock_verify
    ):
        mock_verify.return_value = self.payload

        user = User.objects.create_user(
            email="google@example.com",
            password=None,
            first_name="Existing",
            is_active=True,
        )

        SocialAccount.objects.create(
            user=user,
            provider=SocialAccount.Provider.GOOGLE,
            provider_user_id="google-user-123",
        )

        response = self.post_google_login()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["id"], user.id)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(SocialAccount.objects.count(), 1)

    @patch(
        "apps.accounts.controllers.google_login.verify_google_credential"
    )
    def test_invalid_google_credential_returns_401(
        self, mock_verify
    ):
        mock_verify.side_effect = InvalidGoogleToken(
            "Invalid or expired Google credential."
        )

        response = self.post_google_login()

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(SocialAccount.objects.count(), 0)

    @patch(
        "apps.accounts.controllers.google_login.verify_google_credential"
    )
    def test_existing_unlinked_email_returns_409(
        self, mock_verify
    ):
        mock_verify.return_value = self.payload

        existing_user = User.objects.create_user(
            email="google@example.com",
            password="ExistingPassword123!",
        )

        response = self.post_google_login()

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT,
        )
        self.assertEqual(
            response.data["code"],
            "google_account_link_required",
        )
        self.assertEqual(response.data["email"], "google@example.com")
        self.assertNotIn("access", response.data)
        self.assertEqual(User.objects.count(), 1)
        self.assertFalse(
            SocialAccount.objects.filter(
                user=existing_user
            ).exists()
        )

    @patch(
        "apps.accounts.controllers.google_login.verify_google_credential"
    )
    def test_inactive_linked_account_returns_401(
        self, mock_verify
    ):
        mock_verify.return_value = self.payload

        inactive_user = User.objects.create_user(
            email="google@example.com",
            password=None,
            is_active=False,
        )

        SocialAccount.objects.create(
            user=inactive_user,
            provider=SocialAccount.Provider.GOOGLE,
            provider_user_id="google-user-123",
        )

        response = self.post_google_login()

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(SocialAccount.objects.count(), 1)

    def test_missing_credential_returns_400(self):
        response = self.client.post(
            self.url,
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(SocialAccount.objects.count(), 0)


class GoogleSharedFlowTests(APITestCase):
    """Register and Login share this endpoint; behaviour must not differ."""

    PASSWORD = "ManualPassword123!"

    def setUp(self):
        self.url = reverse("accounts:google-login")
        self.payload = {
            "sub": "google-user-999",
            "email": "shared@example.com",
            "email_verified": True,
            "given_name": "Shared",
            "family_name": "User",
            "iss": "accounts.google.com",
        }

    def post(self, data=None):
        body = {"credential": "mock-google-credential"}
        body.update(data or {})
        return self.client.post(self.url, body, format="json")

    def make_manual_user(self, **overrides):
        values = {
            "email": "shared@example.com",
            "password": self.PASSWORD,
            "is_active": True,
        }
        values.update(overrides)
        password = values.pop("password")
        user = User.objects.create_user(**values)
        user.email_verified_at = user.email_verified_at or timezone.now()
        user.save(update_fields=["email_verified_at"])
        if password:
            user.set_password(password)
            user.save(update_fields=["password"])
        return user

    def link(self, user, sub="google-user-999"):
        return SocialAccount.objects.create(
            user=user,
            provider=SocialAccount.Provider.GOOGLE,
            provider_user_id=sub,
        )

    @patch("apps.accounts.controllers.google_login.verify_google_credential")
    def test_linked_account_signs_in_without_password(self, mock_verify):
        mock_verify.return_value = self.payload
        user = self.make_manual_user()
        self.link(user)

        response = self.post()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["id"], user.id)
        self.assertTrue(response.data["access"])

    @patch("apps.accounts.controllers.google_login.verify_google_credential")
    def test_linked_account_ignores_supplied_password(self, mock_verify):
        mock_verify.return_value = self.payload
        user = self.make_manual_user()
        self.link(user)

        response = self.post({"password": "wrong-password"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    @patch("apps.accounts.controllers.google_login.verify_google_credential")
    def test_new_google_account_is_created_verified(self, mock_verify):
        mock_verify.return_value = self.payload

        response = self.post()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user = User.objects.get(email="shared@example.com")
        self.assertIsNotNone(user.email_verified_at)
        self.assertFalse(user.has_usable_password())
        self.assertTrue(response.data["user"]["email_verified"])

    @patch("apps.accounts.controllers.google_login.verify_google_credential")
    def test_manual_account_requires_password_to_link(self, mock_verify):
        mock_verify.return_value = self.payload
        user = self.make_manual_user()

        response = self.post()

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(
            response.data["code"], "google_account_link_required"
        )
        self.assertFalse(SocialAccount.objects.filter(user=user).exists())

    @patch("apps.accounts.controllers.google_login.verify_google_credential")
    def test_manual_account_links_with_correct_password(self, mock_verify):
        mock_verify.return_value = self.payload
        user = self.make_manual_user()

        response = self.post({"password": self.PASSWORD})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["id"], user.id)
        self.assertTrue(
            SocialAccount.objects.filter(
                user=user,
                provider=SocialAccount.Provider.GOOGLE,
                provider_user_id="google-user-999",
            ).exists()
        )
        self.assertEqual(User.objects.count(), 1)

    @patch("apps.accounts.controllers.google_login.verify_google_credential")
    def test_manual_account_wrong_password_is_rejected(self, mock_verify):
        mock_verify.return_value = self.payload
        user = self.make_manual_user()

        response = self.post({"password": "not-the-password"})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            response.data["code"], "google_link_password_invalid"
        )
        self.assertFalse(SocialAccount.objects.filter(user=user).exists())
        self.assertNotIn("access", response.data)

    @patch("apps.accounts.controllers.google_login.verify_google_credential")
    def test_inactive_manual_account_cannot_link(self, mock_verify):
        mock_verify.return_value = self.payload
        user = self.make_manual_user(is_active=False)

        response = self.post({"password": self.PASSWORD})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(SocialAccount.objects.filter(user=user).exists())

    @patch("apps.accounts.controllers.google_login.verify_google_credential")
    def test_inactive_linked_account_cannot_sign_in(self, mock_verify):
        mock_verify.return_value = self.payload
        user = self.make_manual_user(is_active=False)
        self.link(user)

        response = self.post()

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn("access", response.data)

    @patch("apps.accounts.controllers.google_login.verify_google_credential")
    def test_unverified_manual_account_becomes_verified_on_link(
        self, mock_verify
    ):
        mock_verify.return_value = self.payload
        user = self.make_manual_user()
        user.email_verified_at = None
        user.save(update_fields=["email_verified_at"])

        response = self.post({"password": self.PASSWORD})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertIsNotNone(user.email_verified_at)

    @patch("apps.accounts.controllers.google_login.verify_google_credential")
    def test_account_linked_to_other_google_identity_is_conflict(
        self, mock_verify
    ):
        mock_verify.return_value = self.payload
        user = self.make_manual_user()
        self.link(user, sub="different-google-sub")

        response = self.post({"password": self.PASSWORD})

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data["code"], "google_account_conflict")
        self.assertEqual(
            SocialAccount.objects.filter(user=user).count(), 1
        )

    @patch("apps.accounts.controllers.google_login.verify_google_credential")
    def test_google_identity_linked_to_other_user_is_not_reassigned(
        self, mock_verify
    ):
        mock_verify.return_value = self.payload
        other = self.make_manual_user(email="other@example.com")
        self.link(other)

        response = self.post({"password": self.PASSWORD})

        # The sub is linked to another user, so this sign-in resolves to
        # that user, never to the password-matched account.
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["id"], other.id)


class GoogleTokenVerificationTests(APITestCase):
    @patch("apps.accounts.integrations.google_auth.id_token.verify_oauth2_token")
    def test_unverified_google_email_is_rejected(self, mock_verify_token):
        from apps.accounts.integrations.google_auth import (
            InvalidGoogleToken as TokenError,
            verify_google_credential,
        )

        mock_verify_token.return_value = {
            "iss": "accounts.google.com",
            "sub": "sub-1",
            "email": "x@example.com",
            "email_verified": False,
        }

        with self.settings(GOOGLE_CLIENT_ID="client-id"):
            with self.assertRaises(TokenError):
                verify_google_credential("credential")
