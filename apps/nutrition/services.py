from datetime import date
from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Sum, Value
from django.db.models.functions import Coalesce

from .models import GRAM_BASE, MealItem

_DECIMAL = DecimalField(max_digits=12, decimal_places=2)


def _scaled(field: str) -> ExpressionWrapper:
    """แปลงค่าต่อ 100 g เป็นค่าจริงตามน้ำหนักที่กิน แล้วรวมใน SQL"""
    return ExpressionWrapper(
        F("quantity_g") * F(f"food__{field}") / Value(GRAM_BASE), output_field=_DECIMAL
    )


def daily_nutrition_summary(*, user, day: date) -> dict[str, Decimal]:
    zero = Value(Decimal("0"), output_field=_DECIMAL)
    fields = ["calories_kcal", "protein_g", "carbs_g", "fat_g", "fiber_g", "sodium_mg"]

    return MealItem.objects.filter(
        meal__user=user, meal__eaten_at__date=day
    ).aggregate(**{
        f: Coalesce(Sum(_scaled(f)), zero) for f in fields
    })