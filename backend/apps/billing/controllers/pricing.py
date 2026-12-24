from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.serializers import UpdateModuleSubscriptionPriceSerializer
from apps.billing.services.pricing import (
    get_module_subscription_pricing,
    get_platform_admin_billing_overview,
    update_module_subscription_pricing,
)
from apps.platform_admin.permissions import IsPlatformAdmin
from apps.plugin_manager.models import ModuleCatalog


class PlatformAdminModulePricingListView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def get(self, request):
        pricing = get_module_subscription_pricing()
        return Response(pricing)


class PlatformAdminModulePricingUpdateView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def put(self, request, module_key):
        serializer = UpdateModuleSubscriptionPriceSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        try:
            price = update_module_subscription_pricing(
                module_key=module_key,
                requires_subscription=serializer.validated_data[
                    "requires_subscription"
                ],
                monthly_price=serializer.validated_data.get("monthly_price"),
                yearly_price=serializer.validated_data.get("yearly_price"),
                user=request.user,
            )
        except ModuleCatalog.DoesNotExist:
            return Response(
                {"detail": "Module not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(
            {
                "message": "Module pricing updated successfully.",
                "module_key": price.module.key,
                "module_name": price.module.name,
                "requires_subscription": price.module.requires_subscription,
                "monthly_price": price.monthly_price,
                "yearly_price": price.yearly_price,
                "currency": price.currency,
            },
            status=status.HTTP_200_OK,
        )


class PlatformAdminBillingOverviewView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def get(self, request):
        return Response(get_platform_admin_billing_overview())
