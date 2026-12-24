
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.serializers.registration import (
    UserRegistrationSerializer,
)
from apps.accounts.services.registration import register_user


class UserRegistrationView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = register_user(serializer.validated_data)
        user = result["user"]

        return Response(
            {
                "message": (
                    "Registration successful. "
                    "Please verify your email address."
                ),
                "data": {
                    "user_id": user.id,
                    "email": user.email,
                },
            },
            status=status.HTTP_201_CREATED,
        )
