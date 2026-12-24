from django.conf import settings
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.serializers.login import LoginSerializer
from django.utils import timezone
from apps.accounts.services.auth_cookies import set_refresh_cookie


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data["user"]
        # user.last_login = timezone.now()
        # user.save(update_fields=["last_login"])
        refresh = RefreshToken.for_user(user)

        response = Response(
            {
                "message": "Login successful.",
                "user": {
                    "id": user.id,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "email_verified": bool(user.email_verified_at),
                    # "last_login": user.last_login,
                },
                "access": str(refresh.access_token),
            },
            status=status.HTTP_200_OK,
        )

        set_refresh_cookie(response, str(refresh))

        return response