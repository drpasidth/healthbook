"""รวบรวมข้อมูลสุขภาพของผู้ใช้สำหรับส่งให้ AI วิเคราะห์"""

from __future__ import annotations

from datetime import timedelta
from statistics import mean

from django.utils import timezone

from apps.vitals.models import BloodPressure, BloodSugar, WeightLog


def _stats(values: list[float | int]) -> dict | None:
    if not values:
        return None
    return {
        "count": len(values),
        "latest": values[-1],
        "avg": round(mean(values), 1),
        "min": min(values),
        "max": max(values),
    }


def build_health_snapshot(user, *, days: int = 30) -> dict:
    since = timezone.now() - timedelta(days=days)

    bp_qs = list(
        BloodPressure.objects.filter(user=user, measured_at__gte=since).order_by("measured_at")
    )
    weight_qs = list(
        WeightLog.objects.filter(user=user, measured_at__gte=since).order_by("measured_at")
    )
    bs_qs = list(
        BloodSugar.objects.filter(user=user, measured_at__gte=since).order_by("measured_at")
    )

    systolic = [bp.systolic for bp in bp_qs]
    diastolic = [bp.diastolic for bp in bp_qs]
    pulse = [bp.pulse for bp in bp_qs if bp.pulse is not None]
    weights = [float(w.weight_kg) for w in weight_qs]
    body_fat = [float(w.body_fat_percent) for w in weight_qs if w.body_fat_percent]
    glucose = [bs.glucose_mg_dl for bs in bs_qs]

    weight_trend = None
    if len(weights) >= 2:
        diff = weights[-1] - weights[0]
        if diff > 0.5:
            weight_trend = "เพิ่มขึ้น"
        elif diff < -0.5:
            weight_trend = "ลดลง"
        else:
            weight_trend = "คงที่"

    return {
        "period_days": days,
        "profile": {
            "age": user.age,
            "sex": user.get_sex_display() if user.sex else None,
            "height_cm": float(user.height_cm) if user.height_cm else None,
            "activity_level": user.get_activity_level_display(),
            "marital_status": user.get_marital_status_display() if user.marital_status else None,
            "education_level": user.get_education_level_display() if user.education_level else None,
        },
        "blood_pressure": {
            "systolic": _stats(systolic),
            "diastolic": _stats(diastolic),
            "pulse_bpm": _stats(pulse),
            "readings": [
                {
                    "at": timezone.localtime(bp.measured_at).strftime("%Y-%m-%d %H:%M"),
                    "systolic": bp.systolic,
                    "diastolic": bp.diastolic,
                    "pulse": bp.pulse,
                }
                for bp in bp_qs[-10:]
            ],
        },
        "weight": {
            "kg": _stats(weights),
            "body_fat_percent": _stats(body_fat),
            "trend": weight_trend,
            "readings": [
                {
                    "at": timezone.localtime(w.measured_at).strftime("%Y-%m-%d %H:%M"),
                    "kg": float(w.weight_kg),
                    "body_fat": float(w.body_fat_percent) if w.body_fat_percent else None,
                }
                for w in weight_qs[-10:]
            ],
        },
        "blood_sugar": {
            "mg_dl": _stats(glucose),
            "readings": [
                {
                    "at": timezone.localtime(bs.measured_at).strftime("%Y-%m-%d %H:%M"),
                    "mg_dl": bs.glucose_mg_dl,
                    "context": bs.get_context_display(),
                }
                for bs in bs_qs[-10:]
            ],
        },
        "record_counts": {
            "blood_pressure": len(bp_qs),
            "weight": len(weight_qs),
            "blood_sugar": len(bs_qs),
        },
    }
