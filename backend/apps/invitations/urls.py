from django.urls import path

from apps.invitations.controllers.acceptance import (
    AcceptInvitationView,
    AcceptNewUserInvitationView,
    ValidateInvitationView,
)
from apps.invitations.controllers.management import (
    CompanyInvitationListCreateView,
    RevokeInvitationView,
    ResendInvitationView,
)

app_name = "invitations"

urlpatterns = [
    path(
        "",
        CompanyInvitationListCreateView.as_view(),
        name="company-invitations",
    ),
    path(
        "validate/",
        ValidateInvitationView.as_view(),
        name="validate-invitation",
    ),
    path(
        "accept/",
        AcceptInvitationView.as_view(),
        name="accept-invitation",
    ),
    path(
        "accept-new-user/",
        AcceptNewUserInvitationView.as_view(),
        name="accept-new-user-invitation",
    ),
    path(
        "<uuid:invitation_id>/resend/",
        ResendInvitationView.as_view(),
        name="resend-invitation",
    ),
    path(
        "<uuid:invitation_id>/revoke/",
        RevokeInvitationView.as_view(),
        name="revoke-invitation",
    ),
]
