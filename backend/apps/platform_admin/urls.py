from django.urls import include, path

from .controllers.companies import (
    PlatformAdminCompanyDetailView,
    PlatformAdminCompanyListView,
    PlatformAdminCompanyStatusView,
)
from .controllers.modules import (
    PlatformAdminModuleAvailabilityView,
    PlatformAdminModuleCompaniesView,
    PlatformAdminModuleListView,
)
from .controllers.overview import PlatformAdminAccessView, PlatformAdminOverviewView

app_name = "platform_admin"

urlpatterns = [
    path("access/", PlatformAdminAccessView.as_view(), name="access"),
    path("overview/", PlatformAdminOverviewView.as_view(), name="overview"),

    path(
        "companies/",
        PlatformAdminCompanyListView.as_view(),
        name="companies",
    ),
    path(
        "companies/<int:pk>/",
        PlatformAdminCompanyDetailView.as_view(),
        name="company-detail",
    ),
    path(
        "companies/<int:pk>/<str:action>/",
        PlatformAdminCompanyStatusView.as_view(),
        name="company-status",
    ),

    path(
        "modules/",
        PlatformAdminModuleListView.as_view(),
        name="modules",
    ),
    path(
        "modules/<str:module_key>/companies/",
        PlatformAdminModuleCompaniesView.as_view(),
        name="module-companies",
    ),

    path(
        "modules/<str:module_key>/availability/",
        PlatformAdminModuleAvailabilityView.as_view(),
        name="module-availability",
    ),

    path(
    "billing/",
    include("apps.billing.urls"),
),
]