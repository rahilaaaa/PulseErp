import json

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.integrations.razorpay import RazorpayGateway
from apps.billing.models import RazorpayWebhookEvent
from apps.billing.services.webhooks import WebhookProcessingError, process_webhook_event


@method_decorator(csrf_exempt, name="dispatch")
class RazorpayWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        signature = request.headers.get("X-Razorpay-Signature")
        if not signature:
            return Response(
                {"detail": "Missing Razorpay webhook signature."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            RazorpayGateway.verify_webhook_signature(request.body, signature)
        except Exception:
            return Response(
                {"detail": "Invalid Razorpay webhook signature."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            payload = json.loads(request.body)
        except (TypeError, ValueError):
            return Response(
                {"detail": "Invalid Razorpay webhook payload."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        event_id = payload.get("id")
        event_type = payload.get("event")

        if not event_id or not event_type:
            return Response(
                {"detail": "Razorpay webhook event metadata is missing."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            result = process_webhook_event(
                event_id=event_id,
                event_type=event_type,
                payload=payload,
            )
        except WebhookProcessingError:
            return Response(
                {"detail": "Webhook processing failed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if result == "failed":
            event = RazorpayWebhookEvent.objects.get(event_id=event_id)
            return Response(
                {"detail": event.error},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {"status": result},
            status=status.HTTP_200_OK,
        )
