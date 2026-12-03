from django.urls import path

from .web_views import (
    HealthbookLoginView,
    HealthbookLogoutView,
    LandingView,
    PrivacyPolicyView,
    RegisterConsentView,
    RegisterView,
    SystemSettingsView,
    TermsView,
)

app_name = "accounts"

urlpatterns = [
    path("", LandingView.as_view(), name="home"),
    path("login/", HealthbookLoginView.as_view(), name="login"),
    path("logout/", HealthbookLogoutView.as_view(), name="logout"),
    path("privacy/", PrivacyPolicyView.as_view(), name="privacy"),
    path("terms/", TermsView.as_view(), name="terms"),
    path("register/consent/", RegisterConsentView.as_view(), name="register_consent"),
    path("register/", RegisterView.as_view(), name="register"),
    path("settings/", SystemSettingsView.as_view(), name="system_settings"),
]
