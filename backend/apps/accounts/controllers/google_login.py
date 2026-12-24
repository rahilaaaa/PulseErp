from django.db import transaction
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect

from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.serializers.google_login import GoogleLoginSerializer
from apps.accounts.services.auth_cookies import set_refresh_cookie
from apps.accounts.integrations.google_auth import (
    InvalidGoogleToken,
    verify_google_credential,
)
from apps.accounts.services.google_account import (
    GoogleAccountConflict,
    GoogleAccountInactive,
    GoogleAccountLinkRequired,
    GoogleLinkPasswordInvalid,
    get_or_create_google_user,
)


GOOGLE_ACCOUNT_LINK_REQUIRED_CODE = "google_account_link_required"

GOOGLE_ACCOUNT_LINK_REQUIRED_MESSAGE = (
    "An account already exists with this email address. "
    "Enter your password to link Google and sign in."
)

GOOGLE_ACCOUNT_CONFLICT_CODE = "google_account_conflict"
GOOGLE_LINK_PASSWORD_INVALID_CODE = "google_link_password_invalid"


class GoogleAuthenticationFailed(APIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Google authentication failed."
    default_code = "google_authentication_failed"


@method_decorator(csrf_protect, name="dispatch")
class GoogleLoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = GoogleLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        password = serializer.validated_data.get("password") or None

        try:
            payload = verify_google_credential(
                serializer.validated_data["credential"]
            )

            with transaction.atomic():
                user = get_or_create_google_user(
                    payload,
                    password=password,
                )

        except InvalidGoogleToken as exc:
            raise GoogleAuthenticationFailed(str(exc))

        except GoogleAccountInactive as exc:
            raise GoogleAuthenticationFailed(str(exc))

        except GoogleLinkPasswordInvalid:
            return Response(
                {
                    "code": GOOGLE_LINK_PASSWORD_INVALID_CODE,
                    "detail": "The password you entered is incorrect.",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        except GoogleAccountConflict as exc:
            return Response(
                {
                    "code": GOOGLE_ACCOUNT_CONFLICT_CODE,
                    "detail": str(exc),
                },
                status=status.HTTP_409_CONFLICT,
            )

        except GoogleAccountLinkRequired:
            # Existing manual account, not linked to Google. Linking needs
            # the account password; the client asks for it and retries.
            return Response(
                {
                    "code": GOOGLE_ACCOUNT_LINK_REQUIRED_CODE,
                    "detail": GOOGLE_ACCOUNT_LINK_REQUIRED_MESSAGE,
                    "email": payload["email"].strip().lower(),
                },
                status=status.HTTP_409_CONFLICT,
            )

        refresh = RefreshToken.for_user(user)

        response = Response(
            {
                "message": "Google login successful.",
                "user": {
                    "id": user.id,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "email_verified": bool(user.email_verified_at),
                },
                "access": str(refresh.access_token),
            },
            status=status.HTTP_200_OK,
        )

        set_refresh_cookie(response, str(refresh))

        return response
