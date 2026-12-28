from rest_framework.exceptions import PermissionDenied

from apps.authorization.access import get_company_permissions
from apps.memberships.models import CompanyMembership

BILLING_VIEW = "billing.view"
BILLING_MANAGE = "billing.manage"
BILLING_CREATE = "billing.create"

BILLING_PERMISSION_MESSAGES = {
    BILLING_VIEW: "You do not have permission to view billing.",
    BILLING_MANAGE: "You do not have permission to manage billing.",
    BILLING_CREATE: "You do not have permission to create subscriptions.",
}


def require_billing_permission(request, codename):
    """
    Authorize a billing operation through the central permission resolver.

    Requires an ACTIVE membership in request.company. Owner access comes from the
    resolver's owner bypass. Role names are not consulted.
    """

    if codename not in BILLING_PERMISSION_MESSAGES:
        raise ValueError(f"Unknown billing permission: {codename}")

    membership_is_active = CompanyMembership.objects.filter(
        company=request.company,
        user=request.user,
        status=CompanyMembership.Status.ACTIVE,
    ).exists()

    if not membership_is_active:
        raise PermissionDenied(
            "You do not have an active membership in this company."
        )

    permissions = get_company_permissions(
        user=request.user,
        company=request.company,
    )

    if codename not in permissions:
        raise PermissionDenied(BILLING_PERMISSION_MESSAGES[codename])
