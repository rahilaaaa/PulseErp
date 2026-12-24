
from apps.memberships.models import MembershipRole, CompanyMembership
from apps.authorization.models import Permission


def get_company_permissions(*, user, company):
    """
    Return all active permissions assigned to the user's active
    membership in the specified company.

    Permissions from multiple roles are combined using union semantics.
    Active owners receive every active company permission, including newly
    registered plugin permissions. Module entitlement checks remain separate.
    """

    if CompanyMembership.objects.filter(
        user=user,
        company=company,
        status=CompanyMembership.Status.ACTIVE,
        role=CompanyMembership.Role.OWNER,
    ).exists():
        return set(Permission.objects.filter(is_active=True).exclude(
            codename__startswith="platform.",
        ).values_list("codename", flat=True))

    permission_codenames = (
        MembershipRole.objects.filter(
            membership__user=user,
            membership__company=company,
            membership__status=CompanyMembership.Status.ACTIVE,
            role__company=company,
            role__role_permissions__permission__is_active=True,
        )
        .values_list(
            "role__role_permissions__permission__codename",
            flat=True,
        )
        .distinct()
    )

    return set(permission_codenames)


def has_company_permission(*, user, company, permission):
    """
    Check whether the user has a specific permission in a company.
    """

    if not isinstance(permission, str) or not permission.strip():
        return False

    return permission in get_company_permissions(
        user=user,
        company=company,
    )
