"""Delegation guard for user-initiated permission grants.

An actor may grant a permission only if the actor effectively holds it. The guard is
used by every user-initiated path that adds privilege:

- role permission replacement (apps.authorization.services.roles.replace_role_permissions)
- member role assignment (apps.authorization.services.membership_roles.replace_membership_roles)
- invitation creation and invitation acceptance (apps.invitations.services)

Rules:

- The actor is required and its account and company membership must be active.
  A missing actor fails closed; it is never treated as trusted.
- The check uses the same resolver as request authorization, so the owner bypass and the
  ACTIVE-membership rule apply unchanged.
- The actor's membership and the roles it holds are locked (SELECT ... FOR UPDATE) before the
  check. Revocations made through the services lock the same rows (an actor's membership for
  role or status changes, a role for permission changes), so a concurrent revocation either
  commits before the check, or waits until the grant has finished. A grant cannot be decided
  against a stale view of the actor's privileges.
- Removals and demotions are not restricted; they cannot increase any member's privileges.

Callers must run inside a transaction (the services are atomic).
"""

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.authorization.access import get_company_permissions
from apps.authorization.models import CompanyRole
from apps.memberships.models import CompanyMembership, MembershipRole


def lock_actor_authority(*, actor_user, company):
    """Lock the actor's membership and the roles it holds in this company."""
    memberships = list(
        CompanyMembership.objects
        .select_for_update()
        .filter(user=actor_user, company=company)
        .order_by("pk")
    )
    if not any(membership.status == CompanyMembership.Status.ACTIVE for membership in memberships):
        raise ValidationError("The delegating actor must be an active member of this company.")
    role_ids = list(
        MembershipRole.objects
        .filter(membership__user=actor_user, membership__company=company)
        .values_list("role_id", flat=True)
    )
    list(
        CompanyRole.objects
        .select_for_update()
        .filter(pk__in=role_ids)
        .order_by("pk")
    )


def assert_actor_can_grant(*, actor_user, company, codenames):
    """Raise ValidationError unless the actor effectively holds every codename.

    Fails closed when actor_user is missing, inactive or has no active membership,
    including when the requested role has no active permissions.
    """
    if actor_user is None or not getattr(actor_user, "pk", None):
        raise ValidationError("A delegating actor is required to grant permissions.")
    if not actor_user.is_active:
        raise ValidationError("The delegating actor account must be active.")

    codenames = set(codenames)

    with transaction.atomic():
        lock_actor_authority(actor_user=actor_user, company=company)
        held = get_company_permissions(user=actor_user, company=company)

    missing = sorted(codenames - held)
    if missing:
        raise ValidationError(
            "You cannot grant permissions you do not hold: " + ", ".join(missing)
        )
