from rest_framework.permissions import BasePermission

from apps.authorization.access import has_company_permission
from apps.company_modules.permissions import HasInstalledModule
from apps.memberships.permissions.company_access import HasActiveCompany


class HasProjectManagementPermission(BasePermission):
    message = "You do not have access to this Project Management capability."
    module_key = "project_management"
    permission_map = {}
    permission_any_map = {}

    def has_permission(self, request, view):
        if not HasActiveCompany().has_permission(request, view):
            return False
        if not HasInstalledModule().has_permission(request, view):
            return False
        any_required = getattr(view, "permission_any_map", {}).get(request.method)
        if any_required:
            return any(
                has_company_permission(
                    user=request.user, company=request.company, permission=codename,
                )
                for codename in any_required
            )
        required = getattr(view, "permission_map", {}).get(request.method)
        if not required:
            return False
        return has_company_permission(
            user=request.user, company=request.company, permission=required,
        )
