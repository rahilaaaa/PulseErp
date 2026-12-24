from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.services.auth_cookies import set_refresh_cookie
from apps.invitations.serializers import (
    AcceptInvitationSerializer,
    AcceptNewUserInvitationSerializer,
    ValidateInvitationSerializer,
)
from apps.invitations.services.acceptance import (
    accept_invitation,
    register_and_accept_invitation,
    validate_invitation,
)


class AcceptInvitationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """Accept an invitation using its secure token."""

        serializer = AcceptInvitationSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        membership = accept_invitation(
            raw_token=serializer.validated_data["token"],
            user=request.user,
        )

        return Response(
            {
                "message": "Invitation accepted successfully.",
                "company": {
                    "id": membership.company_id,
                    "name": membership.company.name,
                },
                "membership": {
                    "id": membership.id,
                    "roles": [
                        {
                            "id": assignment.role_id,
                            "name": assignment.role.name,
                            "slug": assignment.role.slug,
                        }
                        for assignment in (
                            membership.role_assignments.select_related(
                                "role"
                            )
                        )
                    ],
                    "status": membership.status,
                    "joined_at": membership.joined_at,
                },
            },
            status=status.HTTP_200_OK,
        )


class ValidateInvitationView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        serializer = ValidateInvitationSerializer(
            data={"token": request.query_params.get("token", "")}
        )
        serializer.is_valid(raise_exception=True)

        token = serializer.validated_data["token"]
        response_data = validate_invitation(token)

        response = Response(
            response_data,
            status=status.HTTP_200_OK,
        )
        response["Cache-Control"] = "no-store"
        return response


@method_decorator(csrf_protect, name="dispatch")
class AcceptNewUserInvitationView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = AcceptNewUserInvitationSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        user, membership = register_and_accept_invitation(
            raw_token=data["token"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            password=data["password"],
        )

        refresh = RefreshToken.for_user(user)

        response = Response(
            {
                "message": "Account created and invitation accepted.",
                "user": {
                    "id": user.id,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "email_verified": bool(user.email_verified_at),
                },
                "company": {
                    "id": membership.company_id,
                    "name": membership.company.name,
                },
                "membership": {
                    "id": membership.id,
                    "status": membership.status,
                    "roles": [
                        {
                            "id": assignment.role_id,
                            "name": assignment.role.name,
                            "slug": assignment.role.slug,
                        }
                        for assignment in (
                            membership.role_assignments.select_related(
                                "role"
                            )
                        )
                    ],
                },
                "access": str(refresh.access_token),
            },
            status=status.HTTP_201_CREATED,
        )

        set_refresh_cookie(response, str(refresh))

        return response
