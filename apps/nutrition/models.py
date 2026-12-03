from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

GRAM_BASE = Decimal("100")  # ค่าโภชนาการทุกตัวเก็บ "ต่อ 100 กรัม" เสมอ


class FoodSource(models.TextChoices):
    MANUAL = "MANUAL", "กรอกเอง"
    THAI = "THAI", "ฐานข้อมูลอาหารไทย"
    USDA = "USDA", "USDA FoodData Central"


class Food(models.Model):
    name = models.CharField(max_length=200, db_index=True)
    name_en = models.CharField(max_length=200, blank=True)
    source = models.CharField(max_length=16, choices=FoodSource.choices,
                              default=FoodSource.MANUAL)
    external_id = models.CharField(max_length=64, blank=True, db_index=True)

    calories_kcal = models.DecimalField(max_digits=7, decimal_places=2,
                                        validators=[MinValueValidator(0)])
    protein_g = models.DecimalField(max_digits=6, decimal_places=2,
                                    validators=[MinValueValidator(0)])
    carbs_g = models.DecimalField(max_digits=6, decimal_places=2,
                                  validators=[MinValueValidator(0)])
    fat_g = models.DecimalField(max_digits=6, decimal_places=2,
                                validators=[MinValueValidator(0)])
    fiber_g = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    sodium_mg = models.DecimalField(max_digits=8, decimal_places=2, default=0)

    class Meta:
        ordering = ["name"]
        constraints = [
            # กันข้อมูลซ้ำจากการ sync แหล่งภายนอกซ้ำรอบ
            models.UniqueConstraint(
                fields=["source", "external_id"],
                condition=~models.Q(external_id=""),
                name="uniq_food_per_source",
            )
        ]

    def __str__(self) -> str:
        return self.name


class Serving(models.Model):
    """หน่วยตวงแบบไทย เช่น '1 ทัพพี' = 60 g — ให้ user เลือกแทนการชั่ง"""
    food = models.ForeignKey(Food, related_name="servings", on_delete=models.CASCADE)
    label = models.CharField(max_length=50)
    gram_weight = models.DecimalField(max_digits=7, decimal_places=2,
                                      validators=[MinValueValidator(Decimal("0.01"))])

    class Meta:
        unique_together = [("food", "label")]


class MealType(models.TextChoices):
    BREAKFAST = "BREAKFAST", "เช้า"
    LUNCH = "LUNCH", "กลางวัน"
    DINNER = "DINNER", "เย็น"
    SNACK = "SNACK", "ของว่าง"


class Meal(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="meals",
                             on_delete=models.CASCADE)
    eaten_at = models.DateTimeField(db_index=True)
    meal_type = models.CharField(max_length=16, choices=MealType.choices)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-eaten_at"]
        indexes = [models.Index(fields=["user", "-eaten_at"])]  # เร่ง query สรุปรายวัน


class MealItem(models.Model):
    meal = models.ForeignKey(Meal, related_name="items", on_delete=models.CASCADE)
    # PROTECT: ห้ามลบ Food ที่มีประวัติการกิน ไม่งั้นสถิติย้อนหลังพัง
    food = models.ForeignKey(Food, on_delete=models.PROTECT)
    quantity_g = models.DecimalField(max_digits=7, decimal_places=2,
                                     validators=[MinValueValidator(Decimal("0.01"))])

    @property
    def _factor(self) -> Decimal:
        return self.quantity_g / GRAM_BASE

    @property
    def calories_kcal(self) -> Decimal:
        return self.food.calories_kcal * self._factor

    @property
    def protein_g(self) -> Decimal:
        return self.food.protein_g * self._factor

# Create your models here.
