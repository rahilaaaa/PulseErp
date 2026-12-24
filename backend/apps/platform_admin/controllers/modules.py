from django.db import transaction
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.plugin_manager.models import ModuleCatalog
from apps.plugin_manager.services import set_module_status, sync_registered_plugins

from ..pagination import PlatformAdminPagination
from ..permissions import IsPlatformAdmin
from ..repositories import companies_with_module_installed
from ..serializers import (
    PlatformAdminModuleCompanySerializer,
    PlatformAdminModuleSerializer,
    UpdateModuleStatusSerializer,
)
from ..services import get_platform_admin_modules


class PlatformAdminModuleListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        modules = get_platform_admin_modules()

        serializer = PlatformAdminModuleSerializer(
            modules,
            many=True,
        )

        return Response(serializer.data)


class PlatformAdminModuleCompaniesView(ListAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = PlatformAdminModuleCompanySerializer
    pagination_class = PlatformAdminPagination

    def get_queryset(self):
        module_key = self.kwargs["module_key"]

        # Ensure registered plugins have catalog entries.
        sync_registered_plugins()

        if not ModuleCatalog.objects.filter(key=module_key).exists():
            raise NotFound("Module not found.")

        return companies_with_module_installed(module_key=module_key)


class PlatformAdminModuleAvailabilityView(APIView):
    permission_classes = [IsPlatformAdmin]

    @transaction.atomic
    def patch(self, request, module_key):
        serializer = UpdateModuleStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            module = set_module_status(
                module_key=module_key,
                status=serializer.validated_data["status"],
                user=request.user,
            )
        except ModuleCatalog.DoesNotExist:
            raise NotFound("Module not found.")
        except ValueError as exc:
            raise ValidationError({"status": str(exc)})

        return Response({
            "key": module.key,
            "name": module.name,
            "status": module.status,
            "is_registered": module.is_registered,
        })
