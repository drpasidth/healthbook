from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import BloodPressureViewSet, WeightLogViewSet, BloodSugarViewSet

router = DefaultRouter()
router.register(r"blood-pressure", BloodPressureViewSet, basename="blood-pressure")
router.register(r"weight", WeightLogViewSet, basename="weight")
router.register(r"blood-sugar", BloodSugarViewSet, basename="blood-sugar")

urlpatterns = [path("", include(router.urls))]