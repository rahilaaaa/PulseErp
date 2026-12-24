from rest_framework.permissions import BasePermission

from apps.authorization.access import has_company_permission
from apps.company_modules.permissions import HasInstalledModule
from apps.memberships.permissions.company_access import HasActiveCompany


class HasHRMSPermission(BasePermission):
    """Require active company context, HRMS access, and one HRMS permission."""

    message = "You do not have access to this HRMS capability."
    permission_codename = None
    permission_map = {}
    permission_any_map = {}

    def has_permission(self, request, view):
        if not HasActiveCompany().has_permission(request, view):
            return False

        module_view = view
        if not getattr(view, "module_key", None):
            module_view = type("HRMSModuleView", (), {"module_key": "hrms"})()

        if not HasInstalledModule().has_permission(request, module_view):
            return False

        permission_map = getattr(view, "permission_map", self.permission_map)
        required_any = getattr(view, "permission_any_map", self.permission_any_map).get(request.method)
        if required_any:
            return any(
                isinstance(item, str)
                and item.startswith("hrms.")
                and has_company_permission(user=request.user, company=request.company, permission=item)
                for item in required_any
            )

        required = permission_map.get(
            request.method,
            None,
        ) or (
            getattr(view, "required_permission", None)
            or getattr(view, "permission_codename", None)
            or self.permission_codename
        )

        if (
            not isinstance(required, str)
            or not required.strip()
            or not required.startswith("hrms.")
        ):
            return False

        return has_company_permission(
            user=request.user,
            company=request.company,
            permission=required,
        )
