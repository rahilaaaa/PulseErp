
from rest_framework.permissions import BasePermission

from apps.authorization.access import has_company_permission


class CanManageInvitations(BasePermission):
    """
    Enforce company permissions for invitation operations.
    """

    message = "You do not have permission to manage company invitations."

    def has_permission(self, request, view):
        company = getattr(request, "company", None)

        if company is None:
            return False

        required_permissions = getattr(
            view,
            "permission_map",
            {},
        ).get(request.method)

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
