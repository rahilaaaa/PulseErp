from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.companies.models import Company

from ..pagination import PlatformAdminPagination
from ..permissions import IsPlatformAdmin
from ..repositories import get_platform_admin_companies_queryset
from ..serializers import CompanyDetailSerializer, CompanyListSerializer
from ..services import set_company_status


class PlatformAdminCompanyListView(generics.ListAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = CompanyListSerializer
    pagination_class = PlatformAdminPagination

    def get_queryset(self):
        queryset = get_platform_admin_companies_queryset()
        params = self.request.query_params

        search = params.get("search", "").strip()
        status = params.get("status", "").strip()
        industry = params.get("industry", "").strip()
        ordering = params.get("ordering", "-created_at").strip()

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(business_email__icontains=search)
                | Q(industry__icontains=search)
            )

        if status:
            if status not in Company.Status.values:
                raise ValidationError({
                    "status": "Invalid company status."
                })

            queryset = queryset.filter(status=status)

        if industry:
            queryset = queryset.filter(industry__iexact=industry)

        allowed_ordering = {
            "name",
            "-name",
            "created_at",
            "-created_at",
            "status",
            "-status",
        }

        if ordering not in allowed_ordering:
            raise ValidationError({
                "ordering": "Invalid ordering field."
            })

        return queryset.order_by(ordering, "id")


class PlatformAdminCompanyDetailView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = CompanyDetailSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return get_platform_admin_companies_queryset()


class PlatformAdminCompanyStatusView(APIView):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, pk, action):
        company = get_object_or_404(Company, pk=pk)

        if action == "suspend":
            if company.status == Company.Status.SUSPENDED:
                return Response(
                    {"detail": "Company is already suspended."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            new_status = Company.Status.SUSPENDED

        elif action == "activate":
            if company.status == Company.Status.ACTIVE:
                return Response(
                    {"detail": "Company is already active."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            new_status = Company.Status.ACTIVE

        else:
            return Response(
                {"detail": "Invalid company action."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        set_company_status(company, status=new_status, actor=request.user)

        return Response({
            "detail": f"Company {action}d successfully.",
            "company": CompanyDetailSerializer(company).data,
        })
