from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authorization.access import get_company_permissions
from apps.company_modules.services.availability import module_available_for_company
from apps.memberships.permissions.company_access import HasActiveCompany
from apps.platform_admin.permissions import IsPlatformAdmin

from .. import services
from ..events import CORE_EVENTS, EVENTS
from ..serializers import PreferenceItemSerializer


PREFERENCES_PERMISSION = "notifications.preferences.manage"


class PreferencesView(APIView):
    """Global per-user choices. The list shows only events relevant to the
    caller in the active company (and platform events for Platform Admins).
    Company members need notifications.preferences.manage to use it."""

    def _visible_events(self, request):
        is_platform_admin = IsPlatformAdmin().has_permission(request, self)
        if request.query_params.get("scope") == "platform":
            if not is_platform_admin:
                raise PermissionDenied("You do not have Platform Admin access.")
            return [key for key, event in EVENTS.items() if event.platform]
        if not HasActiveCompany().has_permission(request, None):
            raise PermissionDenied(HasActiveCompany.message)
        permissions = get_company_permissions(user=request.user, company=request.company)
        if PREFERENCES_PERMISSION not in permissions:
            raise PermissionDenied("You do not have permission to manage notification preferences.")

        available = {}
        keys = []
        for key, event in EVENTS.items():
            if event.platform and not is_platform_admin:
                continue
            if event.permission and event.permission not in permissions:
                continue
            if key not in CORE_EVENTS:
                if event.module not in available:
                    available[event.module] = module_available_for_company(request.company, event.module)
                if not available[event.module]:
                    continue
            keys.append(key)
        return keys

    def get(self, request):
        keys = self._visible_events(request)
        return Response(services.preference_items(request.user, keys))

    def put(self, request):
        keys = self._visible_events(request)
        serializer = PreferenceItemSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        visible = set(keys)
        if any(item["event_type"] not in visible for item in serializer.validated_data):
            raise ValidationError({"detail": "Some preferences are unavailable. Reload your preferences."})
        services.save_preferences(request.user, serializer.validated_data)
        return Response(services.preference_items(request.user, keys))
