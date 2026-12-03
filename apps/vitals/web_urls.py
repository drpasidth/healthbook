from django.urls import path

from apps.nutrition.web_views import (
    BloodPressureAdviceView,
    BloodSugarFoodAdviceView,
    KnowledgeView,
)

from .web_views import (
    BloodPressureCreateView,
    BloodPressureDeleteView,
    BloodPressureListView,
    BloodPressureUpdateView,
    BloodSugarCreateView,
    BloodSugarDeleteView,
    BloodSugarListView,
    BloodSugarUpdateView,
    DashboardView,
    HealthAnalysisView,
    AssistantAskView,
    UpdateHeightView,
    WeightLogCreateView,
    WeightLogDeleteView,
    WeightLogListView,
    WeightLogUpdateView,
)

app_name = "vitals"

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("dashboard/height/", UpdateHeightView.as_view(), name="update_height"),
    path("blood-pressure/", BloodPressureListView.as_view(), name="bp_list"),
    path("blood-pressure/add/", BloodPressureCreateView.as_view(), name="bp_add"),
    path("blood-pressure/<int:pk>/edit/", BloodPressureUpdateView.as_view(), name="bp_edit"),
    path("blood-pressure/<int:pk>/delete/", BloodPressureDeleteView.as_view(), name="bp_delete"),
    path("weight/", WeightLogListView.as_view(), name="weight_list"),
    path("weight/add/", WeightLogCreateView.as_view(), name="weight_add"),
    path("weight/<int:pk>/edit/", WeightLogUpdateView.as_view(), name="weight_edit"),
    path("weight/<int:pk>/delete/", WeightLogDeleteView.as_view(), name="weight_delete"),
    path("blood-sugar/", BloodSugarListView.as_view(), name="blood_sugar_list"),
    path("blood-sugar/add/", BloodSugarCreateView.as_view(), name="blood_sugar_add"),
    path("blood-sugar/<int:pk>/edit/", BloodSugarUpdateView.as_view(), name="blood_sugar_edit"),
    path("blood-sugar/<int:pk>/delete/", BloodSugarDeleteView.as_view(), name="blood_sugar_delete"),
    path("health-analysis/", HealthAnalysisView.as_view(), name="health_analysis"),
    path("assistant/ask/", AssistantAskView.as_view(), name="assistant_ask"),
    path("blood-sugar-foods/", BloodSugarFoodAdviceView.as_view(), name="blood_sugar_foods"),
    path("blood-pressure-advice/", BloodPressureAdviceView.as_view(), name="blood_pressure_advice"),
    path("knowledge/", KnowledgeView.as_view(), name="knowledge"),
]
