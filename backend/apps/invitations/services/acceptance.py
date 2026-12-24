from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from apps.authorization.models import RolePermission
from apps.authorization.services.delegation import assert_actor_can_grant
from apps.companies.models import Company
from apps.invitations.models import Invitation
from apps.invitations.repositories import lock_invitation_by_token_hash
from apps.invitations.services.management import _get_invitation_custom_roles
from apps.invitations.services.tokens import hash_invitation_token
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.notifications import core_events


User = get_user_model()


def validate_invitation(token):
    expired = False

    with transaction.atomic():
        invitation = lock_invitation_by_token_hash(hash_invitation_token(token))

        if invitation is None:
            raise ValidationError("Invalid invitation token.")

        if invitation.status != Invitation.Status.PENDING:
            raise ValidationError(
                "This invitation is no longer available."
            )

        now = timezone.now()

        if invitation.expires_at <= now:
            invitation.status = Invitation.Status.EXPIRED
            invitation.save(
                update_fields=["status", "updated_at"]
            )
            expired = True

        elif invitation.company.status != Company.Status.ACTIVE:
            raise ValidationError(
                "This company is not currently active."
                )
        else:
            account_exists = User.objects.filter(
                email__iexact=invitation.email
            ).exists()

            response_data = {
                "email": invitation.email,
                "company": {
                    "id": invitation.company_id,
                    "name": invitation.company.name,
                },
                "account_exists": account_exists,
                "expires_at": invitation.expires_at,
            }

    # Raise after the transaction commits so the EXPIRED status is persisted.
    if expired:
        raise ValidationError("This invitation has expired.")

    return response_data


def accept_invitation(raw_token, user):
    """
    Accept an invitation for an authenticated, verified user.

    Assign all invitation roles to the resulting company membership.

    Returns:
        CompanyMembership
    """

    token_hash = hash_invitation_token(raw_token)
    expired = False
    membership = None

    with transaction.atomic():
        invitation = lock_invitation_by_token_hash(token_hash)

        if invitation is None:
            raise ValidationError("Invalid invitation token.")

        if invitation.status != Invitation.Status.PENDING:
            raise ValidationError(
                "This invitation is no longer available."
            )

        now = timezone.now()

        if invitation.expires_at <= now:
            invitation.status = Invitation.Status.EXPIRED
            invitation.save(
                update_fields=["status", "updated_at"]
            )
            expired = True

        else:
            if invitation.company.status != Company.Status.ACTIVE:
                raise ValidationError(
                    "Cannot accept an invitation because this company is not active."
                )

            if user.email.strip().lower() != invitation.email.strip().lower():
                raise ValidationError(
                    "This invitation belongs to a different email address."
                )

            if not user.is_active or not user.email_verified_at:
                raise ValidationError(
                    "Your account must be active and email verified."
                )

            # Revalidate role assignments at acceptance time. Invitations
            # may contain custom roles only, belonging to this company.
            invitation_roles = _get_invitation_custom_roles(invitation)

            selected_role_ids = [
                assignment.role_id
                for assignment in invitation_roles
            ]

            # The invitee receives the inviter's delegation. Re-check the inviter's current
            # authority at acceptance: if it was revoked since the invitation was created, the
            # acceptance fails. Fails closed if the inviter no longer has a membership.
            try:
                assert_actor_can_grant(
                    actor_user=invitation.invited_by,
                    company=invitation.company,
                    codenames=RolePermission.objects.filter(
                        role_id__in=selected_role_ids,
                        permission__is_active=True,
                    ).values_list("permission__codename", flat=True),
                )
            except DjangoValidationError as exc:
                raise ValidationError(
                    {"detail": "This invitation can no longer be accepted: " + " ".join(exc.messages)}
                ) from exc

            # Find an existing membership, if one exists.
            membership = (
                CompanyMembership.objects
                .select_for_update()
                .filter(
                    user=user,
                    company=invitation.company,
                )
                .first()
            )

            if membership is None:
                membership = CompanyMembership.objects.create(
                    user=user,
                    company=invitation.company,
                    role=CompanyMembership.Role.MEMBER,
                    status=CompanyMembership.Status.ACTIVE,
                    joined_at=now,
                )

            else:
                if membership.status != CompanyMembership.Status.PENDING:
                    raise ValidationError(
                        "You already have a membership in this company."
                    )

                # Never overwrite an existing protected membership.
                has_protected_role = MembershipRole.objects.filter(
                    membership=membership,
                    role__is_protected=True,
                ).exists()

                if has_protected_role:
                    raise ValidationError(
                        "A membership holding a protected role cannot be modified."
                    )

                membership.role = CompanyMembership.Role.MEMBER
                membership.status = CompanyMembership.Status.ACTIVE
                membership.joined_at = now

                membership.save(
                    update_fields=[
                        "role",
                        "status",
                        "joined_at",
                        "updated_at",
                    ]
                )

            # Replace any existing assignments on a pending membership.
            MembershipRole.objects.filter(
                membership=membership,
            ).delete()

            MembershipRole.objects.bulk_create([
                MembershipRole(
                    membership=membership,
                    role_id=role_id,
                )
                for role_id in selected_role_ids
            ])

            # Mark invitation accepted only after role assignment succeeds.
            invitation.status = Invitation.Status.ACCEPTED
            invitation.accepted_at = now

            invitation.save(
                update_fields=[
                    "status",
                    "accepted_at",
                    "updated_at",
                ]
            )

            core_events.invitation_accepted(invitation, user)

    # Raise outside the transaction so the EXPIRED status is committed.
    if expired:
        raise ValidationError("This invitation has expired.")

    return membership


def register_and_accept_invitation(
    raw_token,
    first_name,
    last_name,
    password,
):
    """
    Create a new verified user and accept their invitation atomically.

    The invitation determines the user's email, company, and roles.
    """

    expired = False
    user = None
    membership = None

    with transaction.atomic():
        token_hash = hash_invitation_token(raw_token)

        invitation = lock_invitation_by_token_hash(token_hash)

        if invitation is None:
            raise ValidationError("Invalid invitation token.")

        if invitation.status != Invitation.Status.PENDING:
            raise ValidationError(
                "This invitation is no longer available."
            )

        now = timezone.now()

        if invitation.expires_at <= now:
            invitation.status = Invitation.Status.EXPIRED
            invitation.save(
                update_fields=["status", "updated_at"]
            )
            expired = True

        else:
            if invitation.company.status != Company.Status.ACTIVE:
                raise ValidationError(
                    "This company is not currently active."
                )

            email = invitation.email.strip().lower()

            if User.objects.filter(email__iexact=email).exists():
                raise ValidationError({
                    "email": (
                        "An account already exists for this email. "
                        "Please sign in to accept the invitation."
                    )
                })

            try:
                with transaction.atomic():
                    user = User.objects.create_user(
                        email=email,
                        password=password,
                        first_name=first_name.strip(),
                        last_name=last_name.strip(),
                        is_active=True,
                        email_verified_at=now,
                    )

            except IntegrityError as exc:
                raise ValidationError({
                    "email": (
                        "An account already exists for this email. "
                        "Please sign in to accept the invitation."
                    )
                }) from exc

            membership = accept_invitation(
                raw_token=raw_token,
                user=user,
            )

    # Raise after the transaction commits so EXPIRED is persisted.
    if expired:
        raise ValidationError("This invitation has expired.")

    return user, membership
