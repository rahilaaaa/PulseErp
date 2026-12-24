
from rest_framework.permissions import BasePermission


PLATFORM_ADMIN_GROUP = "Platform Admin"


class IsPlatformAdmin(BasePermission):
    """
    Allows access only to active users who are either superusers
    or assigned to the dedicated Platform Admin Django group.
    """

    message = "You do not have Platform Admin access."

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if not user.is_active:
            return False

        # Django superusers manage the whole platform.
        if user.is_superuser:
            return True

        return user.groups.filter(
            name=PLATFORM_ADMIN_GROUP
        ).exists()
