from datetime import date
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models


class Sex(models.TextChoices):
    MALE = "M", "ชาย"
    FEMALE = "F", "หญิง"


class MaritalStatus(models.TextChoices):
    SINGLE = "SINGLE", "โสด"
    MARRIED = "MARRIED", "สมรส"
    DIVORCED = "DIVORCED", "หย่าร้าง/แยกกันอยู่"
    WIDOWED = "WIDOWED", "หม้าย"
    UNSPECIFIED = "UNSPECIFIED", "ไม่ระบุ"


class IncomeRange(models.TextChoices):
    BELOW_15000 = "BELOW_15000", "ต่ำกว่า 15,000 บาท/เดือน"
    RANGE_15000_30000 = "15000_30000", "15,000 - 30,000 บาท/เดือน"
    RANGE_30001_50000 = "30001_50000", "30,001 - 50,000 บาท/เดือน"
    RANGE_50001_100000 = "50001_100000", "50,001 - 100,000 บาท/เดือน"
    ABOVE_100000 = "ABOVE_100000", "มากกว่า 100,000 บาท/เดือน"
    PREFER_NOT = "PREFER_NOT", "ไม่ประสงค์ระบุ"


class EducationLevel(models.TextChoices):
    PRIMARY = "PRIMARY", "ประถมศึกษา"
    SECONDARY = "SECONDARY", "มัธยมศึกษา"
    VOCATIONAL = "VOCATIONAL", "ประกาศนียบัตรวิชาชีพ (ปวช./ปวส.)"
    BACHELOR = "BACHELOR", "ปริญญาตรี"
    MASTER_PLUS = "MASTER_PLUS", "ปริญญาโทขึ้นไป"
    OTHER = "OTHER", "อื่นๆ"
    PREFER_NOT = "PREFER_NOT", "ไม่ประสงค์ระบุ"


class ActivityLevel(models.TextChoices):
    """ตัวคูณ TDEE ตามระดับกิจกรรม (Harris-Benedict activity multipliers)"""
    SEDENTARY = "SEDENTARY", "แทบไม่ออกกำลังกาย"
    LIGHT = "LIGHT", "ออกกำลังเบา 1-3 วัน/สัปดาห์"
    MODERATE = "MODERATE", "ปานกลาง 3-5 วัน/สัปดาห์"
    ACTIVE = "ACTIVE", "หนัก 6-7 วัน/สัปดาห์"
    VERY_ACTIVE = "VERY_ACTIVE", "หนักมาก / ใช้แรงงาน"


ACTIVITY_FACTORS: dict[str, Decimal] = {
    ActivityLevel.SEDENTARY: Decimal("1.2"),
    ActivityLevel.LIGHT: Decimal("1.375"),
    ActivityLevel.MODERATE: Decimal("1.55"),
    ActivityLevel.ACTIVE: Decimal("1.725"),
    ActivityLevel.VERY_ACTIVE: Decimal("1.9"),
}


class User(AbstractUser):
    """Custom user — ต้องประกาศตั้งแต่ migration แรก มิฉะนั้นแก้ทีหลังเจ็บมาก"""
    birth_date = models.DateField(null=True, blank=True)
    sex = models.CharField(max_length=1, choices=Sex.choices, blank=True)
    address = models.TextField(blank=True, verbose_name="ที่อยู่")
    marital_status = models.CharField(
        max_length=16, choices=MaritalStatus.choices, blank=True, verbose_name="สถานะ"
    )
    income_range = models.CharField(
        max_length=20, choices=IncomeRange.choices, blank=True, verbose_name="รายได้"
    )
    education_level = models.CharField(
        max_length=16, choices=EducationLevel.choices, blank=True, verbose_name="การศึกษา"
    )
    height_cm = models.DecimalField(
        max_digits=5, decimal_places=1, null=True, blank=True,
        validators=[MinValueValidator(50), MaxValueValidator(280)],
    )
    activity_level = models.CharField(
        max_length=16, choices=ActivityLevel.choices, default=ActivityLevel.SEDENTARY
    )
    daily_calorie_goal = models.PositiveIntegerField(null=True, blank=True)
    daily_protein_goal_g = models.PositiveIntegerField(null=True, blank=True)

    @property
    def age(self) -> int | None:
        if not self.birth_date:
            return None
        today = date.today()
        return today.year - self.birth_date.year - (
            (today.month, today.day) < (self.birth_date.month, self.birth_date.day)
        )


class ConsentRecord(models.Model):
    """บันทึกการยินยอม PDPA / เงื่อนไขการใช้งาน"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="consent_records",
    )
    consent_type = models.CharField(max_length=32)
    version = models.CharField(max_length=16)
    accepted_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ("-accepted_at",)

    def __str__(self) -> str:
        return f"{self.user_id} {self.consent_type} v{self.version}"


class LoginLog(models.Model):
    """ประวัติการเข้าใช้งาน (logbook) — บันทึกทุกครั้งที่ผู้ใช้ล็อกอินสำเร็จ"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="login_logs",
    )
    username = models.CharField(max_length=150)
    logged_in_at = models.DateTimeField(auto_now_add=True, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ("-logged_in_at",)
        verbose_name = "ประวัติการเข้าใช้งาน"
        verbose_name_plural = "ประวัติการเข้าใช้งาน"

    def __str__(self) -> str:
        return f"{self.username} @ {self.logged_in_at:%Y-%m-%d %H:%M}"


class SystemSetting(models.Model):
    """ค่าตั้งระบบที่ superuser แก้ผ่านหน้าเว็บ"""

    key = models.CharField(max_length=64, unique=True)
    value = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="system_setting_updates",
    )

    class Meta:
        ordering = ("key",)

    def __str__(self) -> str:
        return self.key
