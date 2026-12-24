from rest_framework.permissions import BasePermission

from .services.availability import module_available_for_company


class HasInstalledModule(BasePermission):
    """
    Allow access only when the module is installed, enabled,
    globally available, and properly subscribed if required.

    The view must define its module_key attribute.
    """

    message = (
        "This module is unavailable, not enabled for your company, "
        "or its subscription is inactive or expired."
    )

    def has_permission(self, request, view):
        company = getattr(request, "company", None)
        module_key = getattr(view, "module_key", None)

        if company is None or not module_key:
            return False

        return module_available_for_company(company, module_key)
