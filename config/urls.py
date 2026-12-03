"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from apps.nutrition.views import FoodViewSet, MealViewSet
from apps.vitals.views import (
    BloodPressureViewSet,
    WeightLogViewSet,
    BloodSugarViewSet,
    HealthAnalysisAPIView,
)

router = DefaultRouter()
router.register("foods", FoodViewSet, basename="food")
router.register("meals", MealViewSet, basename="meal")
router.register("weights", WeightLogViewSet, basename="weight")
router.register("blood-pressure", BloodPressureViewSet, basename="bp")
router.register("blood-sugar", BloodSugarViewSet, basename="blood-sugar")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health-analysis/", HealthAnalysisAPIView.as_view(), name="health_analysis_api"),
    path("api/", include(router.urls)),
    path("api/auth/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    path("api/vitals/", include("apps.vitals.urls")),
    path("", include("apps.accounts.web_urls")),
    path("", include("apps.vitals.web_urls")),
]
