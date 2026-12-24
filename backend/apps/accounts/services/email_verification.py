
import hashlib
import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import EmailVerification


def create_verification_token(user):
    """
    Create a secure verification token.

    Only the SHA-256 hash is stored in the database.
    The raw token is returned for use in the verification email.
    """
    raw_token = secrets.token_urlsafe(32)

    token_hash = hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()

    with transaction.atomic():
        EmailVerification.objects.filter(
            user=user,
            used_at__isnull=True,
        ).update(used_at=timezone.now())

        verification = EmailVerification.objects.create(
            user=user,
            token_hash=token_hash,
            expires_at=timezone.now() + timedelta(hours=24),
        )

    return raw_token, verification


def verify_email_token(raw_token):
    """
    Verify an email token and activate only the associated user.
    """
    if not raw_token:
        return False

    token_hash = hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()

    with transaction.atomic():
        try:
            verification = (
                EmailVerification.objects
                .select_for_update()
                .select_related("user")
                .get(token_hash=token_hash)
            )
        except EmailVerification.DoesNotExist:
            return False

        now = timezone.now()

        if not verification.is_valid:
            return False

        user = verification.user

        user.is_active = True
        user.email_verified_at = now
        user.save(
            update_fields=["is_active", "email_verified_at"]
        )

        verification.used_at = now
        verification.save(update_fields=["used_at"])

    return True
