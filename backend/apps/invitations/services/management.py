from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from rest_framework.exceptions import NotFound, ValidationError

from apps.authorization.models import CompanyRole, RolePermission
from apps.authorization.services.delegation import assert_actor_can_grant
from apps.invitations.integrations import INVITATION_EXPIRY_DAYS, send_invitation_email
from apps.invitations.models import Invitation, InvitationRole, InvitationResendAttempt
from apps.invitations.services.tokens import generate_invitation_token, hash_invitation_token
from apps.memberships.models import CompanyMembership


MAX_INVITATION_RESENDS = 3
RESEND_WINDOW = timedelta(hours=1)


def _get_invitation_custom_roles(invitation):
    """Return validated custom-role assignments for an invitation."""
    invitation_roles = list(
        InvitationRole.objects
        .select_related("role")
        .filter(invitation=invitation)
    )

    if not invitation_roles:
        raise ValidationError(
            "This invitation has no assigned roles. "
            "Create a new invitation with valid custom roles."
        )

    for assignment in invitation_roles:
        if assignment.role.company_id != invitation.company_id:
            raise ValidationError(
                "An invitation contains a role from another company."
            )

        if assignment.role.is_system:
            raise ValidationError(
                "System roles cannot be assigned through invitations."
            )

    return invitation_roles


@transaction.atomic
def create_invitation(company, email, role_ids, invited_by):
    """
    Create a company invitation with one or more assigned roles.

    Returns:
        tuple: (invitation, raw_token)
    """

    email = email.strip().lower()
    role_ids = list(role_ids)
    now = timezone.now()

    # At least one role is mandatory.
    if not role_ids:
        raise ValidationError({
            "role_ids": "At least one role must be assigned."
        })

    # Validate role IDs.
    if any(
        isinstance(role_id, bool)
        or not isinstance(role_id, int)
        or role_id <= 0
        for role_id in role_ids
    ):
        raise ValidationError({
            "role_ids": "Role IDs must be valid positive integers."
        })

    # Reject duplicate role IDs.
    if len(role_ids) != len(set(role_ids)):
        raise ValidationError({
            "role_ids": "Duplicate role IDs are not allowed."
        })

    # Validate selected roles against the current company.
    selected_roles = list(
        CompanyRole.objects
        .select_for_update()
        .filter(
            company=company,
            pk__in=role_ids,
        )
    )

    if len(selected_roles) != len(role_ids):
        raise ValidationError({
            "role_ids": (
                "One or more roles do not belong to this company."
            )
        })

    # Invitations may assign custom roles only, never system roles.
    if any(role.is_system for role in selected_roles):
        raise ValidationError({
            "role_ids": (
                "System roles cannot be assigned through invitations. "
                "Select custom roles instead."
            )
        })

    # The inviter may only offer roles whose permissions they effectively hold;
    # otherwise the invitee would receive privileges the inviter cannot grant.
    # Fails closed without an inviter.
    try:
        assert_actor_can_grant(
            actor_user=invited_by,
            company=company,
            codenames=RolePermission.objects.filter(
                role_id__in=role_ids,
                permission__is_active=True,
            ).values_list("permission__codename", flat=True),
        )
    except DjangoValidationError as exc:
        raise ValidationError({"role_ids": exc.messages}) from exc

    # Check whether this email already has a company membership.
    existing_membership = CompanyMembership.objects.filter(
        company=company,
        user__email__iexact=email,
    ).first()

    if existing_membership:
        membership_errors = {
            CompanyMembership.Status.ACTIVE:
                "This user is already a member of the company.",
            CompanyMembership.Status.SUSPENDED:
                "This user's membership is suspended.",
            CompanyMembership.Status.PENDING:
                "This user already has a pending membership.",
            CompanyMembership.Status.REMOVED:
                "This user's previous membership was removed.",
        }

        error_message = membership_errors.get(
            existing_membership.status
        )

        if error_message:
            raise ValidationError({
                "email": error_message
            })

    # Expire previous pending invitations that have passed their expiry.
    Invitation.objects.filter(
        company=company,
        email=email,
        status=Invitation.Status.PENDING,
        expires_at__lte=now,
    ).update(
        status=Invitation.Status.EXPIRED,
        updated_at=now,
    )

    # Prevent duplicate pending invitations.
    existing_invitation = Invitation.objects.filter(
        company=company,
        email=email,
        status=Invitation.Status.PENDING,
    ).exists()

    if existing_invitation:
        raise ValidationError({
            "email": (
                "A pending invitation already exists for this email."
            )
        })

    raw_token = generate_invitation_token()

    # Use a nested atomic block so an IntegrityError can be handled
    # without breaking the surrounding transaction.
    try:
        with transaction.atomic():
            invitation = Invitation.objects.create(
                company=company,
                email=email,
                token_hash=hash_invitation_token(raw_token),
                invited_by=invited_by,
                expires_at=now + timedelta(
                    days=INVITATION_EXPIRY_DAYS
                ),
                last_sent_at=now,
            )

    except IntegrityError as exc:
        raise ValidationError({
            "email": (
                "A pending invitation already exists for this email."
            )
        }) from exc

    # Save all selected roles in the same transaction.
    InvitationRole.objects.bulk_create([
        InvitationRole(
            invitation=invitation,
            role=role,
        )
        for role in selected_roles
    ])

    return invitation, raw_token


@transaction.atomic
def resend_invitation(invitation_id, company):
    """
    Resend a pending or expired invitation.

    Policy:
    - Maximum 3 resends per rolling hour.
    - Initial invitation does not count as a resend.
    - A new token invalidates the previous token.
    - Expiry is extended by 7 days.
    """

    invitation = (
        Invitation.objects
        .select_for_update()
        .filter(
            id=invitation_id,
            company=company,
        )
        .first()
    )

    if invitation is None:
        raise ValidationError("Invitation not found.")

    if invitation.status not in [
        Invitation.Status.PENDING,
        Invitation.Status.EXPIRED,
    ]:
        raise ValidationError(
            "Only pending or expired invitations can be resent."
        )

    now = timezone.now()

    # Prevent restoring an expired invitation when another
    # pending invitation already exists for the same email.
    another_pending = Invitation.objects.filter(
        company=company,
        email=invitation.email,
        status=Invitation.Status.PENDING,
    ).exclude(
        id=invitation.id,
    ).exists()

    if another_pending:
        raise ValidationError(
            "A newer pending invitation already exists for this email."
        )

    # Prevent sending invitations to existing company members.
    existing_membership = CompanyMembership.objects.filter(
        company=company,
        user__email__iexact=invitation.email,
    ).exists()

    if existing_membership:
        raise ValidationError(
            "A membership already exists for this user. "
            "The invitation cannot be resent."
        )

    # Do not resend invitations whose role assignments were removed,
    # or whose assignments are no longer valid custom roles.
    _get_invitation_custom_roles(invitation)

    # Count resend attempts within the previous hour.
    window_start = now - RESEND_WINDOW

    recent_attempts = InvitationResendAttempt.objects.filter(
        invitation=invitation,
        created_at__gt=window_start,
    ).count()

    if recent_attempts >= MAX_INVITATION_RESENDS:
        raise ValidationError(
            "Maximum of 3 resends per hour reached. Try again later."
        )

    # Generate a new secure token.
    raw_token = generate_invitation_token()

    invitation.token_hash = hash_invitation_token(raw_token)
    invitation.status = Invitation.Status.PENDING
    invitation.expires_at = now + timedelta(
        days=INVITATION_EXPIRY_DAYS
    )
    invitation.last_sent_at = now
    invitation.resend_count += 1

    invitation.save(
        update_fields=[
            "token_hash",
            "status",
            "expires_at",
            "last_sent_at",
            "resend_count",
            "updated_at",
        ]
    )

    # Record this resend attempt.
    InvitationResendAttempt.objects.create(
        invitation=invitation,
    )

    # Send email only after the database transaction commits.
    transaction.on_commit(
        lambda: send_invitation_email(invitation, raw_token)
    )

    return invitation


def revoke_invitation(invitation_id, company):
    now = timezone.now()
    expired = False

    with transaction.atomic():
        invitation = (
            Invitation.objects
            .select_for_update()
            .filter(
                id=invitation_id,
                company=company,
            )
            .first()
        )

        if invitation is None:
            raise NotFound("Invitation not found.")

        if invitation.status != Invitation.Status.PENDING:
            raise ValidationError(
                "Only pending invitations can be revoked."
            )

        if invitation.expires_at <= now:
            invitation.status = Invitation.Status.EXPIRED

            invitation.save(
                update_fields=[
                    "status",
                    "updated_at",
                ]
            )

            expired = True

        else:
            invitation.status = Invitation.Status.REVOKED
            invitation.revoked_at = now

            invitation.save(
                update_fields=[
                    "status",
                    "revoked_at",
                    "updated_at",
                ]
            )

    return invitation, expired
