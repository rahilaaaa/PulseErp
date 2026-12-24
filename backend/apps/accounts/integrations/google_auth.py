from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import id_token


class InvalidGoogleToken(Exception):
    pass


def verify_google_credential(credential: str) -> dict:
    if not settings.GOOGLE_CLIENT_ID:
        raise ImproperlyConfigured(
            "GOOGLE_CLIENT_ID is not configured."
        )

    if not credential:
        raise InvalidGoogleToken("Google credential is required.")

    try:
        payload = id_token.verify_oauth2_token(
            credential,
            Request(),
            settings.GOOGLE_CLIENT_ID,
        )
    except (ValueError, GoogleAuthError) as exc:
        raise InvalidGoogleToken(
            "Invalid or expired Google credential."
        ) from exc

    if payload.get("iss") not in (
        "accounts.google.com",
        "https://accounts.google.com",
    ):
        raise InvalidGoogleToken("Invalid Google token issuer.")

    if payload.get("email_verified") is not True:
        raise InvalidGoogleToken(
            "Your Google email address must be verified."
        )

    if not payload.get("sub") or not payload.get("email"):
        raise InvalidGoogleToken(
            "Google did not provide the required identity information."
        )

    return payload