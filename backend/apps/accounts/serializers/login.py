
from django.contrib.auth import authenticate, get_user_model

from rest_framework import serializers


User = get_user_model()


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    def validate(self, attrs):
        email = attrs["email"].strip().lower()
        password = attrs["password"]

        user = authenticate(
            request=self.context.get("request"),
            email=email,
            password=password,
        )

        if user is None:
            raise serializers.ValidationError(
                "Invalid email or password."
            )

        if not user.email_verified_at:
            raise serializers.ValidationError(
                "Please verify your email before logging in."
            )

        if not user.is_active:
            raise serializers.ValidationError(
                "This account is inactive."
            )

        # Do not block login based on company membership status.
        # Company access is checked separately when selecting
        # or accessing a company workspace.

        attrs["user"] = user

        return attrs
