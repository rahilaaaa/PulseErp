from django.db.models import Prefetch

from apps.memberships.models import CompanyMembership, MembershipRole


def company_member_queryset(company):
    """
    Return company memberships with related user and assigned roles
    efficiently loaded.
    """

    return (
        CompanyMembership.objects
        .filter(company=company)
        .select_related("user")
        .prefetch_related(
            Prefetch(
                "role_assignments",
                queryset=(
                    MembershipRole.objects
                    .select_related("role")
                    .order_by("role__name")
                ),
            )
        )
    )


def get_membership_with_company(*, user, company_id):
    return (
        CompanyMembership.objects
        .select_related("company")
        .filter(
            user=user,
            company_id=company_id,
        )
        .first()
    )
