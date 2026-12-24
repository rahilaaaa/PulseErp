from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated

from apps.authorization.permissions import CanViewPermissionCatalog
from apps.authorization.repositories import active_permissions_for_modules
from apps.authorization.serializers import PermissionSerializer
from apps.company_modules.repositories import get_enabled_module_keys
from apps.memberships.permissions.company_access import HasActiveCompany


class PermissionListView(ListAPIView):
    """
    GET /api/authorization/permissions/

    GET /api/authorization/permissions/?module_key=hrms

    Return active permissions from the permission catalog.
    This endpoint is read-only.
    """

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanViewPermissionCatalog,
    ]

    serializer_class = PermissionSerializer

    def get_queryset(self):
        # Plugin permissions appear only while their module is installed
        # and enabled for this company. Core permissions always appear.
        enabled_modules = get_enabled_module_keys(self.request.company)

        module_key = self.request.query_params.get("module_key")
        return active_permissions_for_modules(enabled_modules, module_key)
