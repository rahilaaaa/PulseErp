from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authorization.access import get_company_permissions, has_company_permission
from apps.memberships.permissions.company_access import HasActiveCompany
from apps.platform_admin.permissions import IsPlatformAdmin

from .. import services
from ..events import EVENTS
from ..serializers import PreferenceItemSerializer


PREFERENCES_PERMISSION = "notifications.preferences.manage"


class PreferencesView(APIView):
    """Global per-user choices. The list shows only events relevant to the
    caller in the active company (and platform events for Platform Admins).
    Company members need notifications.preferences.manage to use it."""

    def _check_access(self, request):
        if request.query_params.get("scope") == "platform":
            if not IsPlatformAdmin().has_permission(request, None):
                raise PermissionDenied("You do not have Platform Admin access.")
            return
        if not HasActiveCompany().has_permission(request, None):
            raise PermissionDenied(HasActiveCompany.message)
        if not has_company_permission(
            user=request.user, company=request.company, permission=PREFERENCES_PERMISSION,
        ):
            raise PermissionDenied("You do not have permission to manage notification preferences.")

    def _visible_events(self, request):
        is_platform_admin = IsPlatformAdmin().has_permission(request, None)
        if request.query_params.get("scope") == "platform":
            return [key for key, event in EVENTS.items() if event.platform and is_platform_admin]
        permissions = set()
        if HasActiveCompany().has_permission(request, None):
            permissions = get_company_permissions(user=request.user, company=request.company)
        return [
            key for key, event in EVENTS.items()
            if (is_platform_admin if event.platform
                else event.permission is None or event.permission in permissions)
        ]

    def get(self, request):
        self._check_access(request)
        keys = self._visible_events(request)
        return Response(services.preference_items(request.user, keys))

    def put(self, request):
        self._check_access(request)
        serializer = PreferenceItemSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        services.save_preferences(request.user, serializer.validated_data)
        keys = self._visible_events(request)
        return Response(services.preference_items(request.user, keys))
