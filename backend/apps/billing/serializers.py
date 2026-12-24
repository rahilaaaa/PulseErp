
from rest_framework import serializers

from apps.billing.models import (
    CompanyModuleSubscription,
    ModuleSubscriptionPrice,
)


# --------------------------------------------------
# Platform Admin: Module Pricing
# --------------------------------------------------

class ModuleSubscriptionPriceSerializer(serializers.ModelSerializer):
    module_key = serializers.CharField(
        source="module.key",
        read_only=True,
    )

    module_name = serializers.CharField(
        source="module.name",
        read_only=True,
    )

    module_status = serializers.CharField(
        source="module.status",
        read_only=True,
    )

    requires_subscription = serializers.BooleanField(
        source="module.requires_subscription",
        read_only=True,
    )

    class Meta:
        model = ModuleSubscriptionPrice
        fields = [
            "id",
            "module_key",
            "module_name",
            "module_status",
            "requires_subscription",
            "monthly_price",
            "yearly_price",
            "currency",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "module_key",
            "module_name",
            "module_status",
            "requires_subscription",
            "currency",
            "created_at",
            "updated_at",
        ]


class UpdateModuleSubscriptionPriceSerializer(serializers.Serializer):
    requires_subscription = serializers.BooleanField()

    monthly_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
    )

    yearly_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
    )

    def validate(self, attrs):
        if attrs["requires_subscription"]:
            if attrs.get("monthly_price") is None:
                raise serializers.ValidationError({
                    "monthly_price": "Monthly price is required for paid modules."
                })
            if attrs.get("yearly_price") is None:
                raise serializers.ValidationError({
                    "yearly_price": "Yearly price is required for paid modules."
                })

        return attrs


# --------------------------------------------------
# Company: Create Subscription
# --------------------------------------------------

class CreateSubscriptionSerializer(serializers.Serializer):
    module_key = serializers.SlugField(max_length=100)

    billing_cycle = serializers.ChoiceField(
        choices=CompanyModuleSubscription.BillingCycle.choices,
    )


# --------------------------------------------------
# Company: Create Payment Order
# --------------------------------------------------

class CreatePaymentOrderSerializer(serializers.Serializer):
    subscription_id = serializers.IntegerField(min_value=1)


class CreateRenewalSerializer(serializers.Serializer):
    billing_cycle = serializers.ChoiceField(
        choices=CompanyModuleSubscription.BillingCycle.choices,
        required=False,
    )


# --------------------------------------------------
# Company: Verify Razorpay Payment
# --------------------------------------------------

class VerifyPaymentSerializer(serializers.Serializer):
    payment_reference = serializers.UUIDField()

    razorpay_order_id = serializers.CharField(
        max_length=150,
        trim_whitespace=True,
    )

    razorpay_payment_id = serializers.CharField(
        max_length=150,
        trim_whitespace=True,
    )

    razorpay_signature = serializers.CharField(
        max_length=255,
        trim_whitespace=True,
    )
