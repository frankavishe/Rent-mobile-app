from django.conf import settings
from rest_framework.response import Response
from rest_framework.views import APIView

from ..meta import console_flags
from ..permissions import IsStaff


class MetaView(APIView):
    permission_classes = [IsStaff]

    def get(self, request):
        return Response({
            "console": console_flags(),
            "languages": ["en", "sw"],
            "public_base_url": settings.PUBLIC_BASE_URL,
        })
