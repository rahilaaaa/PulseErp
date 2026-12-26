import logging

from django.shortcuts import get_object_or_404
from django.conf import settings
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import ListAPIView
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.memberships.permissions.company_access import HasActiveCompany
from apps.platform_admin.permissions import IsPlatformAdmin

from .. import realtime, services
from ..models import Notification
from ..serializers import NotificationSerializer


logger = logging.getLogger(__name__)


def feed_for(request):
    """The caller's notifications in exactly one scope.

    Default: the company in the access token. ?scope=platform: Platform
    Admin notifications, which have no company. Nothing else is reachable,
    so another company's notifications can never be read or changed.
    """
    mine = Notification.objects.filter(recipient=request.user)
    if request.query_params.get("scope") == "platform":
        if not IsPlatformAdmin().has_permission(request, None):
            raise PermissionDenied("You do not have Platform Admin access.")
        request.feed_company_id = None
        return mine.filter(company__isnull=True)
    if not HasActiveCompany().has_permission(request, None):
        raise PermissionDenied(HasActiveCompany.message)
    request.feed_company_id = request.company.id
    return mine.filter(company=request.company)


def _feed_changed(request):
    try:
        realtime.push_feed_changed(request.user.id, request.feed_company_id)
    except Exception:
        logger.exception("Could not push feed change")


class WebSocketTicketView(APIView):
    """A 30-second ticket to open the notification WebSocket for the
    caller's current feed (active company, or ?scope=platform)."""

    def post(self, request):
        feed_for(request)  # same access check as the feed itself
        return Response({"ticket": realtime.make_ticket(request.user.id, request.feed_company_id)})


class FeedPagination(CursorPagination):
    ordering = ("-created_at", "-id")
    page_size = settings.PULSE_PAGINATION_PAGE_SIZE
    max_page_size = 25
    page_size_query_param = "page_size"

    


class NotificationListView(ListAPIView):
    serializer_class = NotificationSerializer
    pagination_class = FeedPagination

    def get_queryset(self):
        feed = feed_for(self.request).select_related("actor")
        params = self.request.query_params
        if params.get("unread") == "true":
            feed = feed.filter(is_read=False)
        if params.get("module"):
            feed = feed.filter(module_key=params["module"])
        return feed


class UnreadCountView(APIView):
    def get(self, request):
        return Response({"count": services.unread_count(feed_for(request))})


class MarkReadView(APIView):
    read = True

    def post(self, request, pk):
        feed = feed_for(request)
        get_object_or_404(feed, pk=pk)
        notification = services.mark_read(feed, pk, read=self.read)
        _feed_changed(request)
        return Response(NotificationSerializer(notification).data)


class MarkUnreadView(MarkReadView):
    read = False


class MarkAllReadView(APIView):
    def post(self, request):
        up_to_id = request.data.get("up_to_id")
        if up_to_id is not None and not isinstance(up_to_id, int):
            raise serializers.ValidationError({"up_to_id": "Must be a notification id."})
        updated = services.mark_all_read(feed_for(request), up_to_id=up_to_id)
        if updated:
            _feed_changed(request)
        return Response({"updated": updated})
