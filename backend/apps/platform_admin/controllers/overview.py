from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..permissions import IsPlatformAdmin
from ..serializers import PlatformAdminOverviewSerializer
from ..services import get_platform_admin_overview


class PlatformAdminAccessView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        allowed = IsPlatformAdmin().has_permission(request, self)

        return Response({
            "is_platform_admin": allowed,
        })


class PlatformAdminOverviewView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        data = get_platform_admin_overview()
        serializer = PlatformAdminOverviewSerializer(data)

        return Response(serializer.data)
