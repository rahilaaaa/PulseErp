
from django.contrib.auth import get_user_model
from django.db import transaction

from apps.accounts.integrations.email_sender import send_verification_email
from apps.accounts.services.email_verification import (
    create_verification_token,
)

User = get_user_model()


@transaction.atomic
def register_user(validated_data):
    user = User.objects.create_user(
        email=validated_data["email"],
        password=validated_data["password"],
        first_name=validated_data["first_name"],
        last_name=validated_data["last_name"],
        is_active=False,
    )

    raw_token, verification = create_verification_token(user)

    transaction.on_commit(
        lambda: send_verification_email(user, raw_token)
    )

    return {
        "user": user,
        "verification": verification,
    }
