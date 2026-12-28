from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.integrations.razorpay import RazorpayGateway
from apps.billing.models import CompanyModuleSubscription
from apps.billing.permissions import BILLING_CREATE, BILLING_MANAGE, BILLING_VIEW, require_billing_permission
from apps.billing.serializers import CreateRenewalSerializer, CreateSubscriptionSerializer
from apps.billing.services.payments import PaymentError, create_renewal_payment_order
from apps.billing.services.pricing import validate_paid_module_checkout
from apps.billing.services.subscriptions import (
    SubscriptionError,
    cancel_subscription,
    create_pending_subscription,
    get_company_subscriptions,
)
from apps.memberships.permissions.company_access import HasActiveCompany


class CompanySubscriptionListCreateView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def get(self, request):
        require_billing_permission(request, BILLING_VIEW)

        subscriptions = get_company_subscriptions(request.company)

        data = [
            {
                "id": subscription.id,
                "module_key": subscription.module.key,
                "module_name": subscription.module.name,
                "billing_cycle": subscription.billing_cycle,
                "price_amount": subscription.price_amount,
                "currency": subscription.currency,
                "status": subscription.status,
                "starts_at": subscription.starts_at,
                "expires_at": subscription.expires_at,
                "cancelled_at": subscription.cancelled_at,
                "created_at": subscription.created_at,
                "payment_status": (
                    subscription.payments.order_by("-created_at").first().status
                    if subscription.payments.all()
                    else "not_applicable"
                ),
                "payments": [
                    {
                        "reference": str(payment.reference),
                        "kind": payment.kind,
                        "amount": payment.amount,
                        "currency": payment.currency,
                        "status": payment.status,
                        "paid_at": payment.paid_at,
                        "created_at": payment.created_at,
                    }
                    for payment in subscription.payments.all()
                ],
            }
            for subscription in subscriptions
        ]

        return Response(data)

    def post(self, request):
        require_billing_permission(request, BILLING_CREATE)

        serializer = CreateSubscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        module_key = serializer.validated_data["module_key"]
        billing_cycle = serializer.validated_data["billing_cycle"]

        # Validate the Platform Admin's free/paid decision and price
        # before creating a pending subscription.
        validate_paid_module_checkout(
            module_key=module_key,
            billing_cycle=billing_cycle,
        )

        try:
            subscription = create_pending_subscription(
                company=request.company,
                module_key=module_key,
                billing_cycle=billing_cycle,
                user=request.user,
            )
        except SubscriptionError as exc:
            raise ValidationError({"detail": str(exc)})

        return Response(
            {
                "message": "Pending subscription created.",
                "subscription": {
                    "id": subscription.id,
                    "module_key": subscription.module.key,
                    "module_name": subscription.module.name,
                    "billing_cycle": subscription.billing_cycle,
                    "price_amount": subscription.price_amount,
                    "currency": subscription.currency,
                    "status": subscription.status,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class RenewSubscriptionView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def post(self, request, subscription_id):
        require_billing_permission(request, BILLING_MANAGE)
        serializer = CreateRenewalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        subscription = get_object_or_404(
            CompanyModuleSubscription,
            pk=subscription_id,
            company=request.company,
        )
        try:
            payment = create_renewal_payment_order(
                subscription.id,
                serializer.validated_data.get("billing_cycle"),
            )
        except PaymentError as exc:
            raise ValidationError({"detail": str(exc)})
        gateway = RazorpayGateway()
        return Response({
            "payment_reference": str(payment.reference),
            "razorpay_order_id": payment.gateway_order_id,
            "amount": gateway.to_paise(payment.amount),
            "currency": payment.currency,
            "key_id": gateway.key_id,
        }, status=status.HTTP_201_CREATED)


class CancelSubscriptionView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def post(self, request, subscription_id):
        require_billing_permission(request, BILLING_MANAGE)

        subscription = get_object_or_404(
            CompanyModuleSubscription,
            pk=subscription_id,
            company=request.company,
        )

        try:
            subscription = cancel_subscription(subscription)
        except SubscriptionError as exc:
            raise ValidationError({"detail": str(exc)})

        return Response(
            {
                "message": "Subscription cancelled.",
                "subscription_id": subscription.id,
                "status": subscription.status,
            },
            status=status.HTTP_200_OK,
        )
