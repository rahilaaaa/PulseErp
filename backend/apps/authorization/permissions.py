
from rest_framework.permissions import BasePermission

from apps.authorization.access import has_company_permission


class HasCompanyPermission(BasePermission):
    """Check a permission in the currently selected company."""

    message = "You do not have the required company permission."
    permission_codename = None

    def has_permission(self, request, view):
        company = getattr(request, "company", None)
        if company is None:
            return False

        required = (
            getattr(view, "required_permission", None)
            or getattr(view, "permission_codename", None)
            or self.permission_codename
        )
        if not isinstance(required, str) or not required.strip():
            return False

        return has_company_permission(
            user=request.user, company=company, permission=required
        )


class CanManageCompanyRoles(BasePermission):
    """Authorize role CRUD independently from permission editing."""

    message = "You do not have permission to manage company roles."
    permission_map = {
        "GET": "roles.view",
        "HEAD": "roles.view",
        "POST": "roles.create",
        "PATCH": "roles.update",
        "PUT": "roles.update",
        "DELETE": "roles.delete",
    }

    def has_permission(self, request, view):
        company = getattr(request, "company", None)
        if company is None:
            return False
        if request.method == "OPTIONS":
            return True
        required = self.permission_map.get(request.method)
        return bool(required and has_company_permission(
            user=request.user, company=company, permission=required
        ))


class CanViewPermissionCatalog(BasePermission):
    message = "You do not have permission to view the permission catalog."

    def has_permission(self, request, view):
        company = getattr(request, "company", None)
        return bool(company and (request.method == "OPTIONS" or has_company_permission(
            user=request.user, company=company, permission="roles.permissions.view"
        )))


class CanUpdateRolePermissions(BasePermission):
    message = "You do not have permission to update role permissions."

    def has_permission(self, request, view):
        company = getattr(request, "company", None)
        return bool(company and (request.method == "OPTIONS" or (
            request.method == "PUT" and has_company_permission(
                user=request.user, company=company,
                permission="roles.permissions.update"
            )
        )))
