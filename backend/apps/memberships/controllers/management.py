from django.shortcuts import get_object_or_404

from rest_framework.generics import ListAPIView, RetrieveUpdateAPIView
from rest_framework.permissions import IsAuthenticated

from apps.authorization.permissions import HasCompanyPermission
from apps.memberships.permissions.company_access import HasActiveCompany
from apps.memberships.permissions.company_management import CanManageMemberships
from apps.memberships.repositories import company_member_queryset
from apps.memberships.serializers.management import (
    CompanyMemberSerializer,
    UpdateCompanyMemberSerializer,
)
from apps.memberships.services.members import update_company_member


class CompanyMemberListView(ListAPIView):
    """
    GET /api/memberships/members/

    List members belonging to the active company.
    Requires users.view.
    """

    serializer_class = CompanyMemberSerializer

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        HasCompanyPermission,
    ]

    permission_codename = "users.view"

    def get_queryset(self):
        return (
            company_member_queryset(self.request.company)
            .order_by("-created_at")
        )


class CompanyMemberDetailView(RetrieveUpdateAPIView):
    """
    GET   /api/memberships/members/<id>/
    PATCH /api/memberships/members/<id>/

    GET requires users.view.

    PATCH checks operation-specific permissions:
    - role_ids: roles.assign
    - status=active: users.update
    - status=suspended/removed: users.deactivate
    """

    http_method_names = ["get", "patch", "head", "options"]

    permission_codename = "users.view"

    def get_permissions(self):
        permissions = [
            IsAuthenticated(),
            HasActiveCompany(),
        ]

        if self.request.method in {"GET", "HEAD"}:
            permissions.append(HasCompanyPermission())

        elif self.request.method == "PATCH":
            permissions.append(CanManageMemberships())

        return permissions

    def get_queryset(self):
        return company_member_queryset(self.request.company)

    def get_object(self):
        return get_object_or_404(
            self.get_queryset(),
            pk=self.kwargs["pk"],
        )

    def get_serializer_class(self):
        if self.request.method == "PATCH":
            return UpdateCompanyMemberSerializer

        return CompanyMemberSerializer

    def perform_update(self, serializer):
        update_company_member(
            company=self.request.company,
            actor=self.request.company_membership,
            actor_user=self.request.user,
            serializer=serializer,
        )
