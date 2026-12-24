
from rest_framework.permissions import BasePermission
from rest_framework.exceptions import PermissionDenied

from apps.memberships.models import CompanyMembership
from apps.memberships.repositories import get_membership_with_company


SUSPENDED_MEMBERSHIP_MESSAGE = (
    "Your membership in this company has been suspended. "
    "Please contact your company administrator."
)


class HasActiveCompany(BasePermission):
    message = "You do not have access to an active company."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        token = request.auth

        if not token:
            return False

        company_id = token.get("company_id")

        if not company_id:
            return False

        membership = get_membership_with_company(
            user=request.user,
            company_id=company_id,
        )

        if (
            membership is not None
            and membership.status == CompanyMembership.Status.SUSPENDED
        ):
            raise PermissionDenied({
                "code": "membership_suspended",
                "detail": SUSPENDED_MEMBERSHIP_MESSAGE,
            })

        if (
            membership is None
            or membership.status != CompanyMembership.Status.ACTIVE
            or membership.company.status != "active"
        ):
            return False

        request.company = membership.company
        request.company_membership = membership

        return True
