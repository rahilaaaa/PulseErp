
from django.conf import settings
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect

from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.serializers.token_refresh import (
    CompanyTokenRefreshSerializer,
)

from apps.accounts.services.auth_cookies import (
    clear_refresh_cookie,
    set_refresh_cookie,
)


@method_decorator(csrf_protect, name="dispatch")
class CompanyTokenRefreshView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        refresh_token = request.COOKIES.get(
            settings.REFRESH_COOKIE_NAME
        )

        if not refresh_token:
            response = Response(
                {
                    "code": "refresh_session_missing",
                    "detail": "Your refresh session was not found. Please sign in again.",
                },
                status=401,
            )
            clear_refresh_cookie(response)
            return response

        data = {
            "refresh": refresh_token,
        }

        company_id = request.data.get("company_id")

        if company_id is not None:
            data["company_id"] = company_id

        serializer = CompanyTokenRefreshSerializer(data=data)

        try:
            serializer.is_valid(raise_exception=True)

        except AuthenticationFailed:
            response = Response(
                {
                    "code": "refresh_session_invalid",
                    "detail": (
                        "Your session has expired or is no longer valid. "
                        "Please sign in again."
                    ),
                },
                status=401,
            )

            clear_refresh_cookie(response)
            return response

        result = serializer.validated_data
        rotated_refresh = result.pop("refresh", None)

        response = Response(result)

        if rotated_refresh:
            set_refresh_cookie(response, rotated_refresh)

        return response
