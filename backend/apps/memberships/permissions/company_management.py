
from rest_framework.permissions import BasePermission

from apps.authorization.access import has_company_permission


class CanManageMemberships(BasePermission):
    """
    Authorizes membership updates based on the requested operations.

    role_ids -> roles.assign
    status=active -> users.update
    status=suspended/removed -> users.deactivate

    Multiple operations require all corresponding permissions.
    """

    message = "You do not have permission to perform this membership update."

    STATUS_PERMISSIONS = {
        "active": "users.update",
        "suspended": "users.deactivate",
        "removed": "users.deactivate",
    }

    def has_permission(self, request, view):
        membership = getattr(request, "company_membership", None)
        company = getattr(request, "company", None)

        if membership is None or company is None:
            return False

        required_permissions = set()
        data = request.data

        if "role_ids" in data:
            required_permissions.add("roles.assign")

        if "status" in data:
            status_permission = self.STATUS_PERMISSIONS.get(
                data.get("status")
            )

            if status_permission is None:
                return False

            required_permissions.add(status_permission)

        if not required_permissions:
            return False

        return all(
            has_company_permission(
                user=request.user,
                company=company,
                permission=permission,
            )
            for permission in required_permissions
        )
