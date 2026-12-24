from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import SocialAccount


User = get_user_model()


class GoogleAccountLinkRequired(Exception):
    """An unlinked manual account exists for this email.

    Linking requires the account password, so the client must resubmit
    the credential together with the password.
    """


class GoogleLinkPasswordInvalid(Exception):
    pass


class GoogleAccountConflict(Exception):
    """The Google identity or the ERP account is already linked elsewhere."""


class GoogleAccountInactive(Exception):
    pass


def _google_identity(google_id):
    return (
        SocialAccount.objects
        .select_related("user")
        .filter(
            provider=SocialAccount.Provider.GOOGLE,
            provider_user_id=google_id,
        )
        .first()
    )


def _ensure_active(user):
    if not user.is_active:
        raise GoogleAccountInactive("This ERP account is inactive.")


def get_or_create_google_user(payload, password=None):
    """Resolve the ERP user for a Google-verified identity.

    - Linked Google identity: sign in, no password needed.
    - Existing manual account with the same email: link only when the
      correct password is supplied. Email matches alone never link.
    - No account for the email: create one from the verified identity.
    """
    google_id = payload["sub"]
    email = payload["email"].strip().lower()

    with transaction.atomic():
        social_account = _google_identity(google_id)

        if social_account:
            _ensure_active(social_account.user)
            return social_account.user

        existing = User.objects.filter(email=email).first()

        if existing:
            return _link_existing_account(existing, google_id, password)

        return _create_google_user(payload, email, google_id)


def _link_existing_account(user, google_id, password):
    # One Google identity per ERP account.
    if user.social_accounts.filter(
        provider=SocialAccount.Provider.GOOGLE,
    ).exists():
        raise GoogleAccountConflict(
            "This ERP account is already linked to a different "
            "Google account."
        )

    if not password:
        raise GoogleAccountLinkRequired()

    if not user.check_password(password):
        raise GoogleLinkPasswordInvalid()

    _ensure_active(user)

    try:
        with transaction.atomic():
            SocialAccount.objects.create(
                user=user,
                provider=SocialAccount.Provider.GOOGLE,
                provider_user_id=google_id,
            )
    except IntegrityError:
        raise GoogleAccountConflict(
            "This Google account is already linked to another ERP account."
        )

    # Google verified this email address (enforced by the token check),
    # so an unverified manual account becomes verified now.
    if user.email_verified_at is None:
        user.email_verified_at = timezone.now()
        user.save(update_fields=["email_verified_at"])

    return user


def _create_google_user(payload, email, google_id):
    try:
        # Nested transaction provides a savepoint so a uniqueness
        # race does not break the surrounding transaction.
        with transaction.atomic():
            user = User.objects.create_user(
                email=email,
                first_name=payload.get("given_name", ""),
                last_name=payload.get("family_name", ""),
                is_active=True,
                email_verified_at=timezone.now(),
            )

            # Password sign-in stays unavailable until the user sets a
            # password through a secure flow.
            user.set_unusable_password()
            user.save(update_fields=["password"])

            SocialAccount.objects.create(
                user=user,
                provider=SocialAccount.Provider.GOOGLE,
                provider_user_id=google_id,
            )

            return user

    except IntegrityError:
        # A concurrent request created this identity or email first.
        social_account = _google_identity(google_id)

        if social_account:
            _ensure_active(social_account.user)
            return social_account.user

        raise GoogleAccountLinkRequired()
