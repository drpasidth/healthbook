from django.urls import reverse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])          # root ต้องเปิดสาธารณะ
def api_root(request: Request) -> Response:
    """จุดเริ่มต้นของ API — ให้ client ค้น endpoint ได้เองโดยไม่ต้อง hardcode"""
    return Response({
        "service": "healthbook",
        "version": "1.0.0",
        # build URL จาก reverse() เสมอ ไม่เขียน path ตรง ๆ
        "docs": request.build_absolute_uri(reverse("docs")),
        "vitals": request.build_absolute_uri(reverse("blood-pressure-list")),
    })