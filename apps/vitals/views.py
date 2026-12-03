from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .analysis import analyze_health
from .models import BloodPressure
from .serializers import BloodPressureSerializer


class BloodPressureViewSet(viewsets.ModelViewSet):
    """CRUD ค่าความดันโลหิต — เห็นและแก้ได้เฉพาะข้อมูลของตัวเอง"""

    serializer_class = BloodPressureSerializer
    permission_classes = (IsAuthenticated,)
    filter_backends = (DjangoFilterBackend,)
    filterset_fields = {"measured_at": ["gte", "lte"]}

    def get_queryset(self):
        # กรองด้วย request.user ที่ระดับ queryset = กัน IDOR ครบทุก action
        # (list / retrieve / update / destroy ใช้ get_queryset ร่วมกันหมด)
        return (
            BloodPressure.objects
            .filter(user=self.request.user)
            .select_related("user")          # กัน N+1 ถ้า serializer แตะ field ของ user
        )

    def perform_create(self, serializer):
        # ผูกเจ้าของจากฝั่ง server เท่านั้น
        serializer.save(user=self.request.user)

from .models import BloodPressure, WeightLog, BloodSugar, HealthAnalysisReport
from .serializers import (
    BloodPressureSerializer,
    WeightLogSerializer,
    BloodSugarSerializer,
    HealthAnalysisReportSerializer,
)


class WeightLogViewSet(viewsets.ModelViewSet):
    """CRUD น้ำหนัก — scope เฉพาะเจ้าของข้อมูล"""

    serializer_class = WeightLogSerializer
    permission_classes = (IsAuthenticated,)
    filter_backends = (DjangoFilterBackend,)
    filterset_fields = {"measured_at": ["gte", "lte"]}

    def get_queryset(self):
        return WeightLog.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class BloodSugarViewSet(viewsets.ModelViewSet):
    """CRUD น้ำตาลในเลือด — scope เฉพาะเจ้าของข้อมูล"""

    serializer_class = BloodSugarSerializer
    permission_classes = (IsAuthenticated,)
    filter_backends = (DjangoFilterBackend,)
    filterset_fields = {"measured_at": ["gte", "lte"], "context": ["exact"]}

    def get_queryset(self):
        return BloodSugar.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class HealthAnalysisAPIView(APIView):
    """GET ผลวิเคราะห์ล่าสุด · POST สร้างการวิเคราะห์ใหม่"""

    permission_classes = (IsAuthenticated,)

    def get(self, request):
        report = HealthAnalysisReport.objects.filter(user=request.user).first()
        if not report:
            return Response({"detail": "ยังไม่มีผลวิเคราะห์"}, status=404)
        return Response(HealthAnalysisReportSerializer(report).data)

    def post(self, request):
        data, source = analyze_health(request.user)
        report = HealthAnalysisReport.objects.create(
            user=request.user,
            overall_summary=data["overall_summary"],
            analysis_data=data,
            source=source,
        )
        return Response(HealthAnalysisReportSerializer(report).data, status=201)