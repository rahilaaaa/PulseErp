
from django.urls import path

from apps.billing.controllers.payments import CreatePaymentOrderView, VerifyPaymentView
from apps.billing.controllers.pricing import (
    PlatformAdminBillingOverviewView,
    PlatformAdminModulePricingListView,
    PlatformAdminModulePricingUpdateView,
)
from apps.billing.controllers.subscriptions import (
    CancelSubscriptionView,
    CompanySubscriptionListCreateView,
    RenewSubscriptionView,
)
from apps.billing.controllers.webhooks import RazorpayWebhookView

app_name = "billing"

urlpatterns = [
    # Platform Admin: Pricing
    path(
        "pricing/",
        PlatformAdminModulePricingListView.as_view(),
        name="module-pricing-list",
    ),
    path(
        "pricing/<str:module_key>/",
        PlatformAdminModulePricingUpdateView.as_view(),
        name="module-pricing-update",
    ),
    path(
        "overview/",
        PlatformAdminBillingOverviewView.as_view(),
        name="platform-admin-billing-overview",
    ),

    # Company: Subscriptions
    path(
        "subscriptions/",
        CompanySubscriptionListCreateView.as_view(),
        name="company-subscriptions",
    ),
    path(
        "subscriptions/<int:subscription_id>/cancel/",
        CancelSubscriptionView.as_view(),
        name="cancel-subscription",
    ),
    path(
        "subscriptions/<int:subscription_id>/renew/",
        RenewSubscriptionView.as_view(),
        name="renew-subscription",
    ),

    # Company: Payments
    path(
        "payments/create-order/",
        CreatePaymentOrderView.as_view(),
        name="create-payment-order",
    ),
    path(
        "payments/verify/",
        VerifyPaymentView.as_view(),
        name="verify-payment",
    ),
    path(
        "webhook/",
        RazorpayWebhookView.as_view(),
        name="razorpay-webhook",
    ),
]
