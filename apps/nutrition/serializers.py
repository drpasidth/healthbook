from decimal import Decimal

from django.db import transaction
from rest_framework import serializers

from .models import Food, Meal, MealItem, Serving


class ServingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Serving
        fields = ("id", "label", "gram_weight")


class FoodSerializer(serializers.ModelSerializer):
    servings = ServingSerializer(many=True, read_only=True)

    class Meta:
        model = Food
        fields = (
            "id", "name", "name_en", "source",
            "calories_kcal", "protein_g", "carbs_g", "fat_g",
            "fiber_g", "sodium_mg", "servings",
        )
        read_only_fields = ("source",)  # กัน client ปลอมว่าเป็นข้อมูลจากแหล่งทางการ


class FoodBriefSerializer(serializers.ModelSerializer):
    """ใช้ตอน embed ใน MealItem — ไม่ต้องยิง servings ทั้งชุดให้ payload บวม"""

    class Meta:
        model = Food
        fields = ("id", "name", "calories_kcal", "protein_g", "carbs_g", "fat_g")


class MealItemSerializer(serializers.ModelSerializer):
    # อ่าน = object เต็ม, เขียน = ส่งแค่ id → หลีกเลี่ยง payload ซ้ำซ้อน
    food = FoodBriefSerializer(read_only=True)
    food_id = serializers.PrimaryKeyRelatedField(
        source="food", queryset=Food.objects.all(), write_only=True
    )

    # ทางเลือกที่ 2: ระบุเป็นหน่วยตวง เช่น "2 ทัพพี" แทนการชั่งกรัม
    serving_id = serializers.PrimaryKeyRelatedField(
        source="serving", queryset=Serving.objects.all(),
        write_only=True, required=False, allow_null=True,
    )
    serving_count = serializers.DecimalField(
        max_digits=5, decimal_places=2, write_only=True,
        required=False, min_value=Decimal("0.01"),
    )

    quantity_g = serializers.DecimalField(
        max_digits=7, decimal_places=2, required=False, min_value=Decimal("0.01")
    )

    # ค่าที่คำนวณจาก quantity_g — ให้ client แสดงผลได้เลยโดยไม่ต้องคิดเอง
    calories_kcal = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True
    )
    protein_g = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True
    )

    class Meta:
        model = MealItem
        fields = (
            "id", "food", "food_id", "serving_id", "serving_count",
            "quantity_g", "calories_kcal", "protein_g",
        )

    def validate(self, attrs: dict) -> dict:
        food = attrs.get("food")
        serving = attrs.pop("serving", None)
        serving_count = attrs.pop("serving_count", None)
        quantity_g = attrs.get("quantity_g")

        if serving is not None:
            # serving ต้องเป็นของอาหารชิ้นนั้นจริง — กัน client ผูกมั่ว
            if food is not None and serving.food_id != food.id:
                raise serializers.ValidationError(
                    {"serving_id": "หน่วยตวงนี้ไม่ได้อยู่ในรายการอาหารที่เลือก"}
                )
            attrs["quantity_g"] = serving.gram_weight * (serving_count or Decimal("1"))
        elif quantity_g is None:
            raise serializers.ValidationError(
                "ต้องระบุ quantity_g หรือ serving_id อย่างใดอย่างหนึ่ง"
            )
        return attrs


class MealSerializer(serializers.ModelSerializer):
    items = MealItemSerializer(many=True)
    totals = serializers.SerializerMethodField()

    class Meta:
        model = Meal
        fields = ("id", "eaten_at", "meal_type", "note", "items", "totals", "created_at")
        read_only_fields = ("created_at",)

    def get_totals(self, obj: Meal) -> dict[str, str]:
        """รวมจาก items ที่ prefetch มาแล้ว — N น้อย (ไม่กี่รายการต่อมื้อ) จึงคิดใน Python ได้"""
        items = obj.items.all()
        keys = ("calories_kcal", "protein_g", "carbs_g", "fat_g")
        totals = {k: Decimal("0") for k in keys}
        for item in items:
            factor = item.quantity_g / Decimal("100")
            for k in keys:
                totals[k] += getattr(item.food, k) * factor
        return {k: str(v.quantize(Decimal("0.01"))) for k, v in totals.items()}

    def validate_items(self, value: list) -> list:
        if not value:
            raise serializers.ValidationError("ต้องมีรายการอาหารอย่างน้อย 1 รายการ")
        if len(value) > 50:  # กัน payload ใหญ่เกินจงใจถล่ม DB
            raise serializers.ValidationError("รายการอาหารต่อมื้อไม่เกิน 50 รายการ")
        return value

    @transaction.atomic  # meal กับ items ต้องสำเร็จหรือล้มพร้อมกัน
    def create(self, validated_data: dict) -> Meal:
        items_data = validated_data.pop("items")
        meal = Meal.objects.create(**validated_data)
        MealItem.objects.bulk_create(
            [MealItem(meal=meal, **item) for item in items_data]
        )
        return meal

    @transaction.atomic
    def update(self, instance: Meal, validated_data: dict) -> Meal:
        items_data = validated_data.pop("items", None)

        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()

        # กลยุทธ์ replace-all: ลบของเดิมแล้วสร้างใหม่
        # เหมาะกับ item ที่ไม่มี state ผูกภายนอก และง่ายกว่า diff รายตัวมาก
        if items_data is not None:
            instance.items.all().delete()
            MealItem.objects.bulk_create(
                [MealItem(meal=instance, **item) for item in items_data]
            )
        return instance