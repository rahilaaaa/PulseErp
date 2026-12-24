
from django.urls import path

from . import controllers

app_name = "company_modules"

urlpatterns = [
    path(
        "available/",
        controllers.AvailableModulesView.as_view(),
        name="available",
    ),
    path(
        "",
        controllers.CompanyModulesView.as_view(),
        name="list",
    ),
    path(
        "install/",
        controllers.InstallCompanyModuleView.as_view(),
        name="install",
    ),
    path(
        "uninstall/",
        controllers.UninstallCompanyModuleView.as_view(),
        name="uninstall",
    ),
    path(
        "enable/",
        controllers.EnableCompanyModuleView.as_view(),
        name="enable",
    ),
    path(
        "disable/",
        controllers.DisableCompanyModuleView.as_view(),
        name="disable",
    ),
]
