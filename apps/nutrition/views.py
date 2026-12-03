from datetime import date

from django.utils import timezone
from rest_framework import filters, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.services import ProfileIncompleteError, calculate_tdee
from apps.vitals.models import WeightLog

from .models import Food, Meal
from .serializers import FoodSerializer, MealSerializer
from .services import daily_nutrition_summary


class FoodViewSet(viewsets.ModelViewSet):
    queryset = Food.objects.prefetch_related("servings")
    serializer_class = FoodSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "name_en"]  # ?search=กะเพรา


class MealViewSet(viewsets.ModelViewSet):
    serializer_class = MealSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (Meal.objects
                .filter(user=self.request.user)
                .prefetch_related("items__food"))

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=False, methods=["get"], url_path="daily-summary")
    def daily_summary(self, request):
        """GET /api/meals/daily-summary/?date=2026-08-31"""
        raw_date = request.query_params.get("date")
        try:
            day = date.fromisoformat(raw_date) if raw_date else timezone.localdate()
        except ValueError:
            return Response({"detail": "รูปแบบวันที่ต้องเป็น YYYY-MM-DD"}, status=400)

        user = request.user
        intake = daily_nutrition_summary(user=user, day=day)

        # หา TDEE จากน้ำหนักล่าสุด ถ้าโปรไฟล์ไม่ครบก็คืน None ไม่ต้อง error
        tdee = None
        latest_weight = user.weight_logs.first()  # ordering = -recorded_on
        if latest_weight:
            try:
                tdee = calculate_tdee(user, latest_weight.weight_kg)
            except ProfileIncompleteError:
                tdee = None

        goal_kcal = user.daily_calorie_goal or (int(tdee) if tdee else None)
        consumed = intake["calories_kcal"]

        return Response({
            "date": day,
            "intake": {k: str(v.quantize(Decimal("0.01"))) for k, v in intake.items()},
            "tdee_kcal": str(tdee) if tdee else None,
            "goal_kcal": goal_kcal,
            "remaining_kcal": (goal_kcal - float(consumed)) if goal_kcal else None,
            "protein_goal_g": user.daily_protein_goal_g,
        })
        