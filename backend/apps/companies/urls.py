
from django.urls import path

from apps.companies.controllers.onboarding import (
    CompanyOnboardingCompleteView,
    CompanyOnboardingSetupView,
    CompanyOnboardingStatusView,
)
from apps.companies.controllers.profile import CompanyProfileView

app_name = "companies"

urlpatterns = [
    path("profile/", CompanyProfileView.as_view(), name="profile"),
    path("onboarding/setup/",CompanyOnboardingSetupView.as_view(),name="onboarding-setup",),
    path("onboarding/status/",CompanyOnboardingStatusView.as_view(),name="onboarding-status",),
    path(
    "onboarding/complete/",
    CompanyOnboardingCompleteView.as_view(),
    name="onboarding-complete",
),
]
