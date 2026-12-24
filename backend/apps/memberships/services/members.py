from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError as DRFValidationError,
)

from apps.authorization.services.membership_roles import replace_membership_roles
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.notifications import core_events


@transaction.atomic
def update_company_member(*, company, actor, actor_user, serializer):
    # Lock the target membership until this transaction completes.
    target = (
        CompanyMembership.objects
        .select_for_update()
        .get(
            pk=serializer.instance.pk,
            company=company,
        )
    )

    if target.pk == actor.pk:
        raise PermissionDenied(
            "You cannot modify your own membership."
        )

    # Protect memberships holding the protected Company Admin role.
    has_protected_role = MembershipRole.objects.filter(
        membership=target,
        role__company_id=company.pk,
        role__is_protected=True,
    ).exists()

    if has_protected_role:
        raise PermissionDenied(
            "Memberships holding protected roles cannot be "
            "modified here."
        )

    role_ids = serializer.validated_data.pop(
        "role_ids",
        None,
    )

    previous_status = target.status
    previous_role_ids = set(
        MembershipRole.objects.filter(membership=target).values_list("role_id", flat=True)
    )

    if role_ids is not None:
        try:
            replace_membership_roles(
                membership=target,
                role_ids=role_ids,
                actor_user=actor_user,
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(
                exc.messages
            ) from exc

    # Ensure serializer.save() updates the locked instance.
    serializer.instance = target
    serializer.save()

    if role_ids is not None and set(role_ids) != previous_role_ids:
        role_names = list(
            MembershipRole.objects.filter(membership=target)
            .order_by("role__name").values_list("role__name", flat=True)
        )
        core_events.roles_changed(target, actor=actor_user, role_names=role_names)
    if target.status != previous_status:
        core_events.membership_status_changed(target, actor=actor_user)
