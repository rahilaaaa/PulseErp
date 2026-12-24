
from django.core.exceptions import (
    PermissionDenied as DjangoPermissionDenied,
    ValidationError as DjangoValidationError,
)

from rest_framework import status
from rest_framework.exceptions import (
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.memberships.permissions.company_access import HasActiveCompany

from .serializers import (
    AvailableModuleSerializer,
    CompanyModuleSerializer,
    InstallCompanyModuleSerializer,
    UninstallCompanyModuleSerializer,
    EnableCompanyModuleSerializer,
    DisableCompanyModuleSerializer,
)
from .repositories import get_company_modules
from .services.catalog import get_available_modules
from .services.lifecycle import (
    ModuleNotAvailableError,
    install_company_module,
    uninstall_company_module,
    enable_company_module,
    disable_company_module,
)


class AvailableModulesView(APIView):
    """Return the module catalog with company-specific states."""

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
    ]

    def get(self, request):
        modules = get_available_modules(request.company)

        serializer = AvailableModuleSerializer(
            modules,
            many=True,
        )

        return Response(serializer.data)


class CompanyModulesView(APIView):
    """List all installed modules, including disabled modules."""

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
    ]

    def get(self, request):
        modules = get_company_modules(request.company)

        serializer = CompanyModuleSerializer(
            modules,
            many=True,
        )

        return Response(serializer.data)


class InstallCompanyModuleView(APIView):
    """Install a module for the active company."""

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
    ]

    def post(self, request):
        serializer = InstallCompanyModuleSerializer(
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)

        try:
            module = install_company_module(
                company=request.company,
                user=request.user,
                module_key=serializer.validated_data["module_key"],
            )

        except ModuleNotAvailableError as exc:
            raise NotFound(str(exc))

        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc))

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        response_serializer = CompanyModuleSerializer(module)

        return Response(
            response_serializer.data,
            status=status.HTTP_200_OK,
        )


class UninstallCompanyModuleView(APIView):
    """Uninstall a module without deleting its data."""

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
    ]

    def post(self, request):
        serializer = UninstallCompanyModuleSerializer(
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)

        try:
            module = uninstall_company_module(
                company=request.company,
                user=request.user,
                module_key=serializer.validated_data["module_key"],
            )

        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc))

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        response_serializer = CompanyModuleSerializer(module)

        return Response(
            response_serializer.data,
            status=status.HTTP_200_OK,
        )


class EnableCompanyModuleView(APIView):
    """Enable an already-installed module."""

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
    ]

    def post(self, request):
        serializer = EnableCompanyModuleSerializer(
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)

        try:
            module = enable_company_module(
                company=request.company,
                user=request.user,
                module_key=serializer.validated_data["module_key"],
            )

        except ModuleNotAvailableError as exc:
            raise NotFound(str(exc))

        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc))

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        response_serializer = CompanyModuleSerializer(module)

        return Response(
            response_serializer.data,
            status=status.HTTP_200_OK,
        )


class DisableCompanyModuleView(APIView):
    """Disable an installed module without uninstalling it."""

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
    ]

    def post(self, request):
        serializer = DisableCompanyModuleSerializer(
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)

        try:
            module = disable_company_module(
                company=request.company,
                user=request.user,
                module_key=serializer.validated_data["module_key"],
            )

        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc))

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        response_serializer = CompanyModuleSerializer(module)

        return Response(
            response_serializer.data,
            status=status.HTTP_200_OK,
        )
