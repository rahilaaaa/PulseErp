from django.core.exceptions import ValidationError
from django.db import transaction

from apps.authorization.models import CompanyRole, RolePermission
from apps.authorization.services.delegation import assert_actor_can_grant
from apps.memberships.models import CompanyMembership, MembershipRole


@transaction.atomic
def replace_membership_roles(*, membership, role_ids, actor_user):
    """
    Replace all role assignments for a company membership.

    Security rules:
    - Roles must belong to the membership's company.
    - Protected roles cannot be assigned through this service.
    - Memberships holding protected roles cannot be modified.
    - actor_user is required. Every role newly assigned must have all of its permissions
      effectively held by that actor. A missing actor fails closed.
    - All changes happen atomically.
    """

    if role_ids is None:
        raise ValidationError("Role IDs must be provided.")

    role_ids = list(role_ids)

    if any(
        isinstance(role_id, bool)
        or not isinstance(role_id, int)
        or role_id <= 0
        for role_id in role_ids
    ):
        raise ValidationError("Role IDs must be valid positive integers.")

    requested_ids = set(role_ids)

    # Lock the membership to prevent concurrent role modifications.
    locked_membership = (
        CompanyMembership.objects
        .select_for_update()
        .get(pk=membership.pk)
    )

    # Lock current assignments and inspect their protection status.
    current_assignments = list(
        MembershipRole.objects
        .select_for_update()
        .select_related("role")
        .filter(membership=locked_membership)
    )

    if any(assignment.role.is_protected for assignment in current_assignments):
        raise ValidationError(
            "Memberships holding protected roles cannot be modified "
            "through ordinary membership management."
        )

    # Fetch only roles belonging to this membership's company.
    selected_roles = list(
        CompanyRole.objects
        .select_for_update()
        .filter(
            pk__in=requested_ids,
            company_id=locked_membership.company_id,
        )
    )

    if len(selected_roles) != len(requested_ids):
        raise ValidationError(
            "One or more selected roles do not exist in this company."
        )

    if any(role.is_protected for role in selected_roles):
        raise ValidationError(
            "Protected roles cannot be assigned through ordinary "
            "membership management."
        )

    existing_ids = {
        assignment.role_id
        for assignment in current_assignments
    }

    # Remove roles that are no longer selected.
    MembershipRole.objects.filter(
        membership=locked_membership,
    ).exclude(
        role_id__in=requested_ids,
    ).delete()

    # Add newly selected roles.
    new_ids = requested_ids - existing_ids

    # Fails closed without an actor. Removals alone still require an actor, but grant nothing.
    assert_actor_can_grant(
        actor_user=actor_user,
        company=locked_membership.company,
        codenames=RolePermission.objects.filter(
            role_id__in=new_ids,
            permission__is_active=True,
        ).values_list("permission__codename", flat=True),
    )

    MembershipRole.objects.bulk_create(
        [
            MembershipRole(
                membership=locked_membership,
                role_id=role_id,
            )
            for role_id in new_ids
        ]
    )

    return list(
        MembershipRole.objects
        .filter(membership=locked_membership)
        .select_related("role")
        .order_by("role__name")
    )
