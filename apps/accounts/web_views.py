from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, FormView, TemplateView

from .ai_config import (
    KEY_OPENAI_API_KEY,
    KEY_OPENAI_MODEL,
    get_openai_api_key,
    get_openai_model,
    mask_api_key,
    set_setting,
)
from .consent import (
    CONSENT_SESSION_KEY,
    PRIVACY_POLICY_VERSION,
    TERMS_VERSION,
)
from .forms import RegisterConsentForm, RegisterForm, SystemSettingsForm
from .models import ConsentRecord


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _has_registration_consent(request) -> bool:
    return bool(request.session.get(CONSENT_SESSION_KEY))


class LandingView(TemplateView):
    """Public home — logged-in users go straight to their dashboard."""

    template_name = "accounts/landing.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("vitals:dashboard")
        return super().dispatch(request, *args, **kwargs)


class HealthbookLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


class HealthbookLogoutView(LogoutView):
    next_page = reverse_lazy("accounts:home")


class PrivacyPolicyView(TemplateView):
    template_name = "accounts/privacy.html"


class TermsView(TemplateView):
    template_name = "accounts/terms.html"


class RegisterConsentView(FormView):
    """ยอมรับ PDPA และเงื่อนไขก่อนเข้าหน้าสมัครสมาชิก"""

    form_class = RegisterConsentForm
    template_name = "accounts/register_consent.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("vitals:dashboard")
        if _has_registration_consent(request):
            return redirect("accounts:register")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        request = self.request
        request.session[CONSENT_SESSION_KEY] = True
        request.session["registration_consent_at"] = timezone.now().isoformat()
        messages.success(request, "ยอมรับเงื่อนไขเรียบร้อย กรุณากรอกข้อมูลสมัครสมาชิก")
        return redirect("accounts:register")


class RegisterView(CreateView):
    form_class = RegisterForm
    template_name = "accounts/register.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("vitals:dashboard")
        if not _has_registration_consent(request):
            messages.info(request, "กรุณายอมรับนโยบายความเป็นส่วนตัวและเงื่อนไขการใช้งานก่อนสมัครสมาชิก")
            return redirect("accounts:register_consent")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        ip = _client_ip(self.request)
        ConsentRecord.objects.create(
            user=self.object,
            consent_type="privacy",
            version=PRIVACY_POLICY_VERSION,
            ip_address=ip,
        )
        ConsentRecord.objects.create(
            user=self.object,
            consent_type="terms",
            version=TERMS_VERSION,
            ip_address=ip,
        )
        login(self.request, self.object)
        self.request.session.pop(CONSENT_SESSION_KEY, None)
        self.request.session.pop("registration_consent_at", None)
        messages.success(self.request, "สมัครสมาชิกสำเร็จ ยินดีต้อนรับ!")
        return response

    def get_success_url(self):
        return reverse_lazy("vitals:dashboard")


class SuperuserRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_superuser

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        raise PermissionDenied("เฉพาะ superuser เท่านั้นที่ตั้งค่า OpenAI ได้")


class SystemSettingsView(SuperuserRequiredMixin, FormView):
    """Superuser ตั้งค่า OpenAI API key ผ่านหน้าเว็บ"""

    form_class = SystemSettingsForm
    template_name = "accounts/system_settings.html"
    success_url = reverse_lazy("accounts:system_settings")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        key = get_openai_api_key()
        ctx["api_key_masked"] = mask_api_key(key) if key else None
        ctx["api_key_configured"] = bool(key)
        ctx["current_model"] = get_openai_model()
        return ctx

    def form_valid(self, form):
        user = self.request.user
        if form.cleaned_data.get("clear_api_key"):
            set_setting(KEY_OPENAI_API_KEY, "", user=user)
        else:
            new_key = form.cleaned_data.get("openai_api_key", "").strip()
            if new_key:
                set_setting(KEY_OPENAI_API_KEY, new_key, user=user)
        set_setting(KEY_OPENAI_MODEL, form.cleaned_data["openai_model"].strip(), user=user)
        messages.success(self.request, "บันทึกการตั้งค่าเรียบร้อย")
        return super().form_valid(form)
