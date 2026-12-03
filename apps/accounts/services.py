from decimal import Decimal, ROUND_HALF_UP

from .models import ACTIVITY_FACTORS, Sex, User


class ProfileIncompleteError(ValueError):
    """โยนเมื่อข้อมูลไม่พอคำนวณ — ให้ caller ตัดสินใจว่าจะ 400 หรือคืน None"""


def calculate_bmr(*, weight_kg: Decimal, height_cm: Decimal, age: int, sex: str) -> Decimal:
    """Mifflin-St Jeor equation — แม่นกว่า Harris-Benedict สำหรับคนทั่วไป"""
    base = (Decimal("10") * weight_kg
            + Decimal("6.25") * height_cm
            - Decimal("5") * age)
    offset = Decimal("5") if sex == Sex.MALE else Decimal("-161")
    return (base + offset).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def calculate_tdee(user: User, weight_kg: Decimal) -> Decimal:
    if not (user.height_cm and user.sex and user.age is not None):
        raise ProfileIncompleteError("ต้องกรอก ส่วนสูง / เพศ / วันเกิด ก่อน")

    bmr = calculate_bmr(
        weight_kg=weight_kg, height_cm=user.height_cm, age=user.age, sex=user.sex
    )
    factor = ACTIVITY_FACTORS[user.activity_level]
    return (bmr * factor).quantize(Decimal("1"), rounding=ROUND_HALF_UP)