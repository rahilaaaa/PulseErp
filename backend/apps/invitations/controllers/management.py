from django.db import IntegrityError, transaction

from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.invitations.integrations import send_invitation_email
from apps.invitations.models import Invitation
from apps.invitations.permissions import CanManageInvitations
from apps.invitations.repositories import company_invitations
from apps.invitations.serializers import CreateInvitationSerializer, InvitationSerializer
from apps.invitations.services.management import (
    create_invitation,
    resend_invitation,
    revoke_invitation,
)
from apps.memberships.permissions.company_access import HasActiveCompany


class CompanyInvitationListCreateView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageInvitations,
    ]

    permission_map = {
        "GET": {"users.view"},
        "POST": {"users.invite", "roles.assign"},
    }

    def get(self, request):
        """List invitations belonging to the active company."""

        invitations = company_invitations(request.company)

        serializer = InvitationSerializer(
            invitations,
            many=True,
        )

        return Response(serializer.data)

    def post(self, request):
        """Create a new company invitation with assigned roles."""

        serializer = CreateInvitationSerializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        role_ids = serializer.validated_data["role_ids"]

        try:
            invitation, raw_token = create_invitation(
                company=request.company,
                email=email,
                role_ids=role_ids,
                invited_by=request.user,
            )

        except IntegrityError as exc:
            raise ValidationError({
                "email": (
                    "A pending invitation already exists "
                    "for this email."
                )
            }) from exc

        # Send invitation email only after database commit.
        transaction.on_commit(
            lambda: send_invitation_email(
                invitation,
                raw_token,
            )
        )

        return Response(
            {
                "message": "Invitation created successfully.",
                "invitation": InvitationSerializer(
                    invitation
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )


class ResendInvitationView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageInvitations,
    ]

    permission_map = {
        "POST": {"users.invite"},
    }

    def post(self, request, invitation_id):
        """Resend an existing pending or expired invitation."""

        invitation = Invitation.objects.filter(
            id=invitation_id,
            company=request.company,
        ).first()

        if invitation is None:
            raise NotFound("Invitation not found.")

        updated_invitation = resend_invitation(
            invitation_id=invitation_id,
            company=request.company,
        )

        return Response(
            {
                "message": "Invitation resent successfully.",
                "invitation": InvitationSerializer(
                    updated_invitation
                ).data,
            },
            status=status.HTTP_200_OK,
        )


class RevokeInvitationView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageInvitations,
    ]

    permission_map = {
        "PATCH": {"users.invite"},
    }

    def patch(self, request, invitation_id):
        """Revoke a pending invitation."""

        invitation, expired = revoke_invitation(
            invitation_id=invitation_id,
            company=request.company,
        )

        if expired:
            return Response(
                {
                    "detail": "This invitation has expired."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "message": "Invitation revoked successfully.",
                "invitation": InvitationSerializer(
                    invitation
                ).data,
            },
            status=status.HTTP_200_OK,
        )
