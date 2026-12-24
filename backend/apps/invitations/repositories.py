from apps.invitations.models import Invitation


def company_invitations(company):
    return (
        company.invitations
        .select_related("invited_by")
        .prefetch_related("role_assignments__role")
        .order_by("-created_at")
    )


def lock_invitation_by_token_hash(token_hash):
    return (
        Invitation.objects
        .select_for_update()
        .select_related("company")
        .filter(token_hash=token_hash)
        .first()
    )
