from rest_framework import serializers

from .models import BloodPressure


class BloodPressureSerializer(serializers.ModelSerializer):
    class Meta:
        model = BloodPressure
        fields = (
            "id", "systolic", "diastolic", "pulse",
            "measured_at", "note", "created_at",
        )
        # user มาจาก request.user เท่านั้น ห้ามให้ client ส่งมาเอง
        read_only_fields = ("id", "created_at")

    def validate(self, attrs):
        """ตรวจความสัมพันธ์ระหว่าง field — ทำที่นี่ ไม่ใช่ที่ field เดี่ยว ๆ"""
        # ตอน PATCH บาง field อาจไม่ถูกส่งมา ต้อง fallback เป็นค่าเดิมใน instance
        systolic = attrs.get("systolic", getattr(self.instance, "systolic", None))
        diastolic = attrs.get("diastolic", getattr(self.instance, "diastolic", None))

        if systolic is not None and diastolic is not None and systolic <= diastolic:
            raise serializers.ValidationError(
                {"systolic": "ค่า systolic ต้องมากกว่า diastolic"}
            )
        return attrs

from .models import BloodPressure, WeightLog, BloodSugar

class WeightLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = WeightLog
        fields = ("id", "weight_kg", "body_fat_percent",
                  "measured_at", "note", "created_at")
        read_only_fields = ("id", "created_at")


class BloodSugarSerializer(serializers.ModelSerializer):
    class Meta:
        model = BloodSugar
        fields = ("id", "glucose_mg_dl", "context", "measured_at", "note", "created_at")
        read_only_fields = ("id", "created_at")


from .models import HealthAnalysisReport


class HealthAnalysisReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = HealthAnalysisReport
        fields = ("id", "overall_summary", "analysis_data", "source", "created_at")
        read_only_fields = fields
