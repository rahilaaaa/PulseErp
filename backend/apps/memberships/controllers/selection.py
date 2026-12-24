
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.memberships.models import CompanyMembership
from apps.memberships.permissions.company_access import SUSPENDED_MEMBERSHIP_MESSAGE
from apps.memberships.repositories import get_membership_with_company
from apps.memberships.serializers.selection import (
    CompanySelectionSerializer,
)
from apps.memberships.services.access_tokens import create_company_access_token


class ActiveCompanyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CompanySelectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        company_id = serializer.validated_data["company_id"]

        membership = get_membership_with_company(
            user=request.user,
            company_id=company_id,
        )

        if (
            membership is not None
            and membership.status == CompanyMembership.Status.SUSPENDED
        ):
            return Response(
                {
                    "code": "membership_suspended",
                    "detail": SUSPENDED_MEMBERSHIP_MESSAGE,
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if (
            membership is None
            or membership.status != CompanyMembership.Status.ACTIVE
            or membership.company.status != "active"
        ):
            return Response(
                {
                    "code": "company_access_denied",
                    "detail": "You do not have access to this company.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        access_token = create_company_access_token(
            request.user,
            membership,
        )

        return Response(
            {
                "message": "Company selected successfully.",
                "active_company": {
                    "id": membership.company.id,
                    "name": membership.company.name,
                    "role": membership.role,
                },
                "access": access_token,
            },
            status=status.HTTP_200_OK,
        )
