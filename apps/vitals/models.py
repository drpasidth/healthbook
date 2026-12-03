from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from decimal import Decimal

class BloodPressure(models.Model):
    """บันทึกค่าความดันโลหิตรายครั้งของผู้ใช้"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,          # อ้างผ่าน settings เสมอ ไม่ hardcode User
        on_delete=models.CASCADE,
        related_name="blood_pressures",
    )
    # ใส่ validator กันค่าที่เป็นไปไม่ได้ทางสรีรวิทยา
    systolic = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(50), MaxValueValidator(300)]
    )
    diastolic = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(30), MaxValueValidator(200)]
    )
    pulse = models.PositiveSmallIntegerField(
        null=True, blank=True,
        validators=[MinValueValidator(20), MaxValueValidator(250)]
    )
    measured_at = models.DateTimeField(db_index=True)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-measured_at",)
        # index ตรงกับ query pattern หลัก: ดึงของ user คนเดียวเรียงตามเวลา
        indexes = [models.Index(fields=["user", "-measured_at"])]

    def __str__(self) -> str:
        return f"{self.user_id}: {self.systolic}/{self.diastolic} @ {self.measured_at:%Y-%m-%d %H:%M}"
    
class WeightLog(models.Model):
    """บันทึกน้ำหนัก/องค์ประกอบร่างกายรายครั้ง"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="weight_logs",
    )
    # ใช้ Decimal ไม่ใช่ Float — ค่าน้ำหนักเป็นข้อมูลสุขภาพ ต้องไม่มี rounding error
    weight_kg = models.DecimalField(
        max_digits=5, decimal_places=2,          # รองรับถึง 999.99 kg
        validators=[MinValueValidator(Decimal("2.00")),
                    MaxValueValidator(Decimal("500.00"))],
    )
    body_fat_percent = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True,
        validators=[MinValueValidator(Decimal("1.0")),
                    MaxValueValidator(Decimal("70.0"))],
    )
    measured_at = models.DateTimeField(db_index=True)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-measured_at",)
        indexes = [models.Index(fields=["user", "-measured_at"])]
        constraints = [
            # กันบันทึกซ้ำ timestamp เดียวกันของ user คนเดิม
            models.UniqueConstraint(
                fields=["user", "measured_at"], name="uniq_weightlog_user_measured_at"
            )
        ]

    def __str__(self) -> str:
        return f"{self.user_id}: {self.weight_kg} kg @ {self.measured_at:%Y-%m-%d}"


class BloodSugarContext(models.TextChoices):
    FASTING = "FASTING", "ก่อนอาหาร (งดอาหาร)"
    BEFORE_MEAL = "BEFORE_MEAL", "ก่อนมื้ออาหาร"
    AFTER_MEAL = "AFTER_MEAL", "หลังมื้ออาหาร (2 ชม.)"
    BEDTIME = "BEDTIME", "ก่อนนอน"
    RANDOM = "RANDOM", "สุ่ม/อื่นๆ"


class BloodSugar(models.Model):
    """บันทึกค่าน้ำตาลในเลือดรายครั้ง"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="blood_sugars",
    )
    glucose_mg_dl = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(20), MaxValueValidator(600)],
        help_text="mg/dL",
    )
    context = models.CharField(
        max_length=16,
        choices=BloodSugarContext.choices,
        default=BloodSugarContext.RANDOM,
    )
    measured_at = models.DateTimeField(db_index=True)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-measured_at",)
        indexes = [models.Index(fields=["user", "-measured_at"])]

    def __str__(self) -> str:
        return f"{self.user_id}: {self.glucose_mg_dl} mg/dL @ {self.measured_at:%Y-%m-%d %H:%M}"


class HealthAnalysisReport(models.Model):
    """บันทึกผลการวิเคราะห์สุขภาพด้วย AI หรือกฎพื้นฐาน"""

    SOURCE_AI = "ai"
    SOURCE_RULES = "rules"
    SOURCE_CHOICES = [(SOURCE_AI, "AI"), (SOURCE_RULES, "กฎพื้นฐาน")]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="health_analyses",
    )
    overall_summary = models.TextField()
    analysis_data = models.JSONField()
    source = models.CharField(max_length=8, choices=SOURCE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=["user", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.user_id} analysis @ {self.created_at:%Y-%m-%d %H:%M}"