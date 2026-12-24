from django.core.exceptions import (
    PermissionDenied as DjangoPermissionDenied,
    ValidationError as DjangoValidationError,
)

from rest_framework import status
from rest_framework.exceptions import (
    PermissionDenied as DRFPermissionDenied,
    ValidationError as DRFValidationError,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.companies.serializers.company import (
    CompanyProfileSerializer,
)
from apps.companies.serializers.onboarding import (
    CompanyOnboardingSetupSerializer,
)
from apps.companies.services import (
    UserAlreadyHasCompany,
    complete_company_onboarding,
    create_company_for_user,
)
from apps.memberships.models import CompanyMembership
from apps.memberships.permissions.company_access import HasActiveCompany


class CompanyOnboardingSetupView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if (
            not request.user.is_active
            or not request.user.email_verified_at
        ):
            return Response(
                {
                    "detail": (
                        "Please verify your email before setting up a company."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = CompanyOnboardingSetupSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        try:
            company, membership = create_company_for_user(
                user=request.user,
                validated_data=serializer.validated_data,
            )
        except UserAlreadyHasCompany:
            return Response(
                {
                    "detail": (
                        "You already have a company membership."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {
                "message": "Company created successfully.",
                "company": CompanyProfileSerializer(company).data,
                "membership": {
                    "id": membership.id,
                    "role": membership.role,
                    "status": membership.status,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class CompanyOnboardingStatusView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
    ]

    def get(self, request):
        company = request.company
        membership = request.company_membership

        if (
            not request.user.is_active
            or not request.user.email_verified_at
        ):
            return Response(
                {
                    "step": "email_verification_required",
                    "onboarding_required": True,
                }
            )

        if not company.onboarding_completed:
            step = (
                "workspace_setup"
                if membership.role == CompanyMembership.Role.OWNER
                else "company_onboarding_incomplete"
            )

            return Response(
                {
                    "step": step,
                    "onboarding_required": True,
                    "company": {
                        "id": company.id,
                        "name": company.name,
                    },
                    "membership": {
                        "id": membership.id,
                        "role": membership.role,
                    },
                }
            )

        return Response(
            {
                "step": "dashboard",
                "onboarding_required": False,
                "company": {
                    "id": company.id,
                    "name": company.name,
                },
                "membership": {
                    "id": membership.id,
                    "role": membership.role,
                },
            }
        )


class CompanyOnboardingCompleteView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
    ]

    def post(self, request):
        try:
            company = complete_company_onboarding(
                company=request.company,
                user=request.user,
            )

        except DjangoPermissionDenied as exc:
            raise DRFPermissionDenied(str(exc))

        except DjangoValidationError as exc:
            raise DRFValidationError(exc.messages)

        return Response(
            {
                "message": (
                    "Company onboarding completed successfully."
                ),
                "onboarding_completed": company.onboarding_completed,
                "company": {
                    "id": company.id,
                    "name": company.name,
                },
            },
            status=status.HTTP_200_OK,
        )
