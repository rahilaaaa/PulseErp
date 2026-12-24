from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.authorization.access import has_company_permission
from apps.companies.permissions import CanManageCompany, CanViewCompanyProfile
from apps.companies.serializers.company import (
    CompanyProfileSerializer,
)
from apps.memberships.permissions.company_access import HasActiveCompany


class CompanyProfileView(RetrieveUpdateAPIView):
    """
    GET   full company profile, requires company.settings.view.
    PATCH update company settings, requires company.settings.update.

    A PATCH response returns the full profile only to callers who can read it.
    Other callers receive the minimal identity (id and name) so that updating
    the profile does not grant profile read access.
    """

    serializer_class = CompanyProfileSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_permissions(self):
        permissions = [
            IsAuthenticated(),
            HasActiveCompany(),
        ]

        if self.request.method == "PATCH":
            permissions.append(CanManageCompany())
        else:
            permissions.append(CanViewCompanyProfile())

        return permissions

    def get_object(self):
        return self.request.company

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        can_read_profile = has_company_permission(
            user=request.user,
            company=request.company,
            permission="company.settings.view",
        )

        if can_read_profile:
            return Response(self.get_serializer(instance).data)

        return Response({"id": instance.pk, "name": instance.name})
