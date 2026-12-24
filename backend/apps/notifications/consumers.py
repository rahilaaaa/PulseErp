from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.contrib.auth import get_user_model
from django.core import signing

from apps.companies.models import Company
from apps.memberships.models import CompanyMembership

from .realtime import group_name, read_ticket
from .services import PLATFORM_ADMIN_GROUP


@database_sync_to_async
def _has_access(user_id, company_id):
    """The same rule as the REST feed: an active membership in an active
    company, or Platform Admin for the platform feed."""
    user = get_user_model().objects.filter(pk=user_id, is_active=True).first()
    if user is None:
        return False
    if company_id is None:
        return user.is_superuser or user.groups.filter(name=PLATFORM_ADMIN_GROUP).exists()
    return CompanyMembership.objects.filter(
        user=user,
        company_id=company_id,
        status=CompanyMembership.Status.ACTIVE,
        company__status=Company.Status.ACTIVE,
    ).exists()


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    """Server-to-client only. Clients read and update state over REST."""

    group = None

    async def connect(self):
        query = parse_qs(self.scope.get("query_string", b"").decode())
        ticket = (query.get("ticket") or [""])[0]
        try:
            user_id, company_id = read_ticket(ticket)
        except signing.BadSignature:
            await self.close(code=4401)
            return
        if not await _has_access(user_id, company_id):
            await self.close(code=4403)
            return

        self.group = group_name(user_id, company_id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") == "ping":
            await self.send_json({"type": "pong"})

    # Group messages: forwarded to the browser unchanged.
    async def notification_created(self, event):
        await self.send_json(event)

    async def feed_changed(self, event):
        await self.send_json(event)

    async def permissions_changed(self, event):
        await self.send_json(event)
