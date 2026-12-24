
from django.urls import path

from apps.memberships.controllers.context import MyCompaniesView
from apps.memberships.controllers.selection import ActiveCompanyView
from apps.memberships.controllers.management import (
    CompanyMemberListView,
    CompanyMemberDetailView,
)
from apps.memberships.controllers.context import CompanyContextView

app_name = "memberships"

urlpatterns = [
    path("my-companies/", MyCompaniesView.as_view(), name="my-companies"),
    path("select-company/", ActiveCompanyView.as_view(), name="select-company"),
    path(
    "company-context/",
    CompanyContextView.as_view(),
    name="company-context",
),
    path("members/", CompanyMemberListView.as_view(), name="company-members"),
    path("members/<int:pk>/", CompanyMemberDetailView.as_view(), name="company-member-detail"),
]
