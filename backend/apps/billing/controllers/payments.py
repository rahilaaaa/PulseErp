from django.core.exceptions import ImproperlyConfigured
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.integrations.razorpay import RazorpayGateway
from apps.billing.models import CompanyModuleSubscription, SubscriptionPayment
from apps.billing.permissions import BILLING_MANAGE, require_billing_permission
from apps.billing.serializers import CreatePaymentOrderSerializer, VerifyPaymentSerializer
from apps.billing.services.payments import PaymentError, create_payment_order, verify_payment
from apps.memberships.permissions.company_access import HasActiveCompany


class CreatePaymentOrderView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def post(self, request):
        require_billing_permission(request, BILLING_MANAGE)

        serializer = CreatePaymentOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        subscription = get_object_or_404(
            CompanyModuleSubscription,
            pk=serializer.validated_data["subscription_id"],
            company=request.company,
        )

        try:
            payment = create_payment_order(subscription.id)
        except PaymentError as exc:
            raise ValidationError({"detail": str(exc)})

        try:
            gateway = RazorpayGateway()
        except ImproperlyConfigured:
            raise ValidationError({
                "detail": "Razorpay payment gateway is not configured."
            })

        return Response(
            {
                "payment_reference": str(payment.reference),
                "razorpay_order_id": payment.gateway_order_id,
                "amount": gateway.to_paise(payment.amount),
                "currency": payment.currency,
                "key_id": gateway.key_id,
            },
            status=status.HTTP_201_CREATED,
        )


class VerifyPaymentView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def post(self, request):
        require_billing_permission(request, BILLING_MANAGE)

        serializer = VerifyPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        payment = get_object_or_404(
            SubscriptionPayment,
            reference=serializer.validated_data["payment_reference"],
            subscription__company=request.company,
        )

        try:
            subscription = verify_payment(
                payment_reference=payment.reference,
                order_id=serializer.validated_data["razorpay_order_id"],
                payment_id=serializer.validated_data["razorpay_payment_id"],
                signature=serializer.validated_data["razorpay_signature"],
                user=request.user,
            )
        except PaymentError as exc:
            raise ValidationError({"detail": str(exc)})

        return Response(
            {
                "message": "Payment verified successfully.",
                "payment_status": SubscriptionPayment.Status.PAID,
                "subscription": {
                    "id": subscription.id,
                    "module_key": subscription.module.key,
                    "status": subscription.status,
                    "starts_at": subscription.starts_at,
                    "expires_at": subscription.expires_at,
                },
            },
            status=status.HTTP_200_OK,
        )
