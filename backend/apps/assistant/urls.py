from django.urls import path

from .invitations import ConfirmInvitation, PrepareInvitation
from .views import Capabilities, Messages

urlpatterns = [
    path("capabilities/", Capabilities.as_view()),
    path("messages/", Messages.as_view()),
    # Not available while PULSE_AI_WRITES is off.
    path("invitations/prepare/", PrepareInvitation.as_view()),
    path("invitations/confirm/", ConfirmInvitation.as_view()),
]
