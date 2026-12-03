import json
from datetime import timedelta

from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, TemplateView, UpdateView

from .analysis import analyze_health
from .assistant import MAX_QUESTION_LEN, answer_question
from apps.accounts.ai_config import get_openai_api_key
from .bmi import bmi_category, calc_bmi
from .forms import BloodPressureForm, WeightLogForm, BloodSugarForm
from .models import BloodPressure, WeightLog, BloodSugar, BloodSugarContext, HealthAnalysisReport


def _bp_category(systolic: int, diastolic: int) -> tuple[str, str]:
    """Return (label, css_class) for blood pressure category."""
    if systolic < 120 and diastolic < 80:
        return "ปกติ", "badge-ok"
    if systolic < 130 and diastolic < 80:
        return "สูงเล็กน้อย", "badge-warn"
    if systolic < 140 or diastolic < 90:
        return "สูงระดับ 1", "badge-warn"
    if systolic < 180 or diastolic < 120:
        return "สูงระดับ 2", "badge-danger"
    return "วิกฤต", "badge-danger"


def _bs_category(glucose: int, context: str) -> tuple[str, str]:
    """Return (label, css_class) for blood sugar category."""
    if context in (BloodSugarContext.FASTING, BloodSugarContext.BEFORE_MEAL, BloodSugarContext.BEDTIME):
        if glucose < 100:
            return "ปกติ", "badge-ok"
        if glucose < 126:
            return "สูงกว่าปกติ", "badge-warn"
        return "สูง", "badge-danger"
    if context == BloodSugarContext.AFTER_MEAL:
        if glucose < 140:
            return "ปกติ", "badge-ok"
        if glucose < 200:
            return "สูงกว่าปกติ", "badge-warn"
        return "สูง", "badge-danger"
    # random / unknown context
    if glucose < 140:
        return "ปกติ", "badge-ok"
    if glucose < 200:
        return "สูงกว่าปกติ", "badge-warn"
    return "สูง", "badge-danger"


CHART_RANGES = {
    "month": ("เดือนนี้", 0),
    "2months": ("2 เดือนล่าสุด", 1),
    "6months": ("6 เดือนล่าสุด", 5),
    "year": ("ปีนี้", None),
}
DEFAULT_CHART_RANGE = "month"


def _months_back(dt, n: int):
    """Return the first day (00:00) of the month that is n months before dt's month."""
    total = dt.year * 12 + (dt.month - 1) - n
    year, month0 = divmod(total, 12)
    return dt.replace(year=year, month=month0 + 1, day=1, hour=0, minute=0, second=0, microsecond=0)


def _chart_range_start(key: str):
    """Start datetime for the selected chart range (calendar-based, includes the current month)."""
    now = timezone.localtime()
    _, months = CHART_RANGES[key]
    if months is None:  # this year
        return now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    return _months_back(now, months)


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "vitals/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user

        range_key = self.request.GET.get("range", DEFAULT_CHART_RANGE)
        if range_key not in CHART_RANGES:
            range_key = DEFAULT_CHART_RANGE
        since = _chart_range_start(range_key)
        ctx["chart_range"] = range_key
        ctx["chart_range_label"] = CHART_RANGES[range_key][0]
        ctx["chart_range_options"] = [
            {"key": k, "label": v[0], "active": k == range_key} for k, v in CHART_RANGES.items()
        ]

        bp_qs = BloodPressure.objects.filter(user=user, measured_at__gte=since).order_by("measured_at")
        weight_qs = WeightLog.objects.filter(user=user, measured_at__gte=since).order_by("measured_at")
        bs_qs = BloodSugar.objects.filter(user=user, measured_at__gte=since).order_by("measured_at")

        latest_bp = BloodPressure.objects.filter(user=user).first()
        latest_weight = WeightLog.objects.filter(user=user).first()
        latest_bs = BloodSugar.objects.filter(user=user).first()

        ctx["latest_bp"] = latest_bp
        ctx["latest_weight"] = latest_weight
        ctx["latest_bs"] = latest_bs
        if latest_bp:
            label, css = _bp_category(latest_bp.systolic, latest_bp.diastolic)
            ctx["bp_category"] = label
            ctx["bp_category_class"] = css
        if latest_bs:
            label, css = _bs_category(latest_bs.glucose_mg_dl, latest_bs.context)
            ctx["bs_category"] = label
            ctx["bs_category_class"] = css

        ctx["bp_count"] = BloodPressure.objects.filter(user=user).count()
        ctx["weight_count"] = WeightLog.objects.filter(user=user).count()
        ctx["bs_count"] = BloodSugar.objects.filter(user=user).count()

        ctx["bp_chart"] = json.dumps({
            "labels": [timezone.localtime(bp.measured_at).strftime("%m/%d %H:%M") for bp in bp_qs],
            "systolic": [bp.systolic for bp in bp_qs],
            "diastolic": [bp.diastolic for bp in bp_qs],
            "pulse": [bp.pulse for bp in bp_qs],
        })
        weight_payload = {
            "labels": [timezone.localtime(w.measured_at).strftime("%m/%d") for w in weight_qs],
            "weight": [float(w.weight_kg) for w in weight_qs],
            "body_fat": [float(w.body_fat_percent) if w.body_fat_percent else None for w in weight_qs],
        }
        if user.height_cm:
            # น้ำหนักในช่วง BMI ปกติ (เกณฑ์เอเชีย 18.5–22.9) สำหรับส่วนสูงของผู้ใช้
            height_m = float(user.height_cm) / 100
            weight_payload["healthy_min"] = round(18.5 * height_m * height_m, 1)
            weight_payload["healthy_max"] = round(22.9 * height_m * height_m, 1)
        ctx["weight_chart"] = json.dumps(weight_payload)
        ctx["bs_chart"] = json.dumps({
            "labels": [timezone.localtime(bs.measured_at).strftime("%m/%d %H:%M") for bs in bs_qs],
            "glucose": [bs.glucose_mg_dl for bs in bs_qs],
        })

        ctx["height_cm"] = user.height_cm
        if user.height_cm and weight_qs:
            height = float(user.height_cm)
            bmi_values = [calc_bmi(float(w.weight_kg), height) for w in weight_qs]
            ctx["bmi_chart"] = json.dumps({
                "labels": [timezone.localtime(w.measured_at).strftime("%m/%d") for w in weight_qs],
                "bmi": bmi_values,
            })
            if latest_weight:
                latest_bmi = calc_bmi(float(latest_weight.weight_kg), height)
                ctx["latest_bmi"] = latest_bmi
                label, css = bmi_category(latest_bmi)
                ctx["bmi_category"] = label
                ctx["bmi_category_class"] = css
        else:
            ctx["bmi_chart"] = json.dumps({"labels": [], "bmi": []})

        ctx["print_date"] = timezone.localtime().strftime("%d/%m/%Y %H:%M")
        return ctx


class UpdateHeightView(LoginRequiredMixin, View):
    """บันทึกส่วนสูงจากแดชบอร์ดเพื่อคำนวณ BMI"""

    def post(self, request):
        raw = request.POST.get("height_cm", "").strip()
        try:
            height = Decimal(raw)
            if height < 50 or height > 280:
                raise ValueError
        except (InvalidOperation, ValueError):
            messages.error(request, "กรุณากรอกส่วนสูง 50–280 ซม.")
            return redirect("vitals:dashboard")

        user = request.user
        user.height_cm = height
        user.save(update_fields=["height_cm"])
        messages.success(request, f"บันทึกส่วนสูง {height} ซม. เรียบร้อย")
        return redirect("vitals:dashboard")


class BloodPressureListView(LoginRequiredMixin, ListView):
    model = BloodPressure
    template_name = "vitals/bp_list.html"
    context_object_name = "readings"
    paginate_by = 20

    def get_queryset(self):
        return BloodPressure.objects.filter(user=self.request.user)


class BloodPressureCreateView(LoginRequiredMixin, CreateView):
    model = BloodPressure
    form_class = BloodPressureForm
    template_name = "vitals/bp_form.html"
    success_url = reverse_lazy("vitals:dashboard")

    def form_valid(self, form):
        form.instance.user = self.request.user
        messages.success(self.request, "บันทึกค่าความดันเรียบร้อย")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["title"] = "บันทึกความดันโลหิต"
        return ctx


class BloodPressureUpdateView(LoginRequiredMixin, UpdateView):
    model = BloodPressure
    form_class = BloodPressureForm
    template_name = "vitals/bp_form.html"
    success_url = reverse_lazy("vitals:bp_list")

    def get_queryset(self):
        return BloodPressure.objects.filter(user=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "อัปเดตค่าความดันเรียบร้อย")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["title"] = "แก้ไขความดันโลหิต"
        return ctx


class BloodPressureDeleteView(LoginRequiredMixin, DeleteView):
    model = BloodPressure
    template_name = "vitals/confirm_delete.html"
    success_url = reverse_lazy("vitals:bp_list")

    def get_queryset(self):
        return BloodPressure.objects.filter(user=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "ลบรายการความดันเรียบร้อย")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["object_label"] = str(self.object)
        ctx["cancel_url"] = reverse_lazy("vitals:bp_list")
        return ctx


class WeightLogListView(LoginRequiredMixin, ListView):
    model = WeightLog
    template_name = "vitals/weight_list.html"
    context_object_name = "readings"
    paginate_by = 20

    def get_queryset(self):
        return WeightLog.objects.filter(user=self.request.user)


class WeightLogCreateView(LoginRequiredMixin, CreateView):
    model = WeightLog
    form_class = WeightLogForm
    template_name = "vitals/weight_form.html"
    success_url = reverse_lazy("vitals:dashboard")

    def form_valid(self, form):
        form.instance.user = self.request.user
        messages.success(self.request, "บันทึกน้ำหนักเรียบร้อย")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["title"] = "บันทึกน้ำหนัก"
        return ctx


class WeightLogUpdateView(LoginRequiredMixin, UpdateView):
    model = WeightLog
    form_class = WeightLogForm
    template_name = "vitals/weight_form.html"
    success_url = reverse_lazy("vitals:weight_list")

    def get_queryset(self):
        return WeightLog.objects.filter(user=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "อัปเดตน้ำหนักเรียบร้อย")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["title"] = "แก้ไขน้ำหนัก"
        return ctx


class WeightLogDeleteView(LoginRequiredMixin, DeleteView):
    model = WeightLog
    template_name = "vitals/confirm_delete.html"
    success_url = reverse_lazy("vitals:weight_list")

    def get_queryset(self):
        return WeightLog.objects.filter(user=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "ลบรายการน้ำหนักเรียบร้อย")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["object_label"] = str(self.object)
        ctx["cancel_url"] = reverse_lazy("vitals:weight_list")
        return ctx


class BloodSugarListView(LoginRequiredMixin, ListView):
    model = BloodSugar
    template_name = "vitals/blood_sugar_list.html"
    context_object_name = "readings"
    paginate_by = 20

    def get_queryset(self):
        return BloodSugar.objects.filter(user=self.request.user)


class BloodSugarCreateView(LoginRequiredMixin, CreateView):
    model = BloodSugar
    form_class = BloodSugarForm
    template_name = "vitals/blood_sugar_form.html"
    success_url = reverse_lazy("vitals:dashboard")

    def form_valid(self, form):
        form.instance.user = self.request.user
        messages.success(self.request, "บันทึกน้ำตาลในเลือดเรียบร้อย")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["title"] = "บันทึกน้ำตาลในเลือด"
        return ctx


class BloodSugarUpdateView(LoginRequiredMixin, UpdateView):
    model = BloodSugar
    form_class = BloodSugarForm
    template_name = "vitals/blood_sugar_form.html"
    success_url = reverse_lazy("vitals:blood_sugar_list")

    def get_queryset(self):
        return BloodSugar.objects.filter(user=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "อัปเดตน้ำตาลในเลือดเรียบร้อย")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["title"] = "แก้ไขน้ำตาลในเลือด"
        return ctx


class BloodSugarDeleteView(LoginRequiredMixin, DeleteView):
    model = BloodSugar
    template_name = "vitals/confirm_delete.html"
    success_url = reverse_lazy("vitals:blood_sugar_list")

    def get_queryset(self):
        return BloodSugar.objects.filter(user=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "ลบรายการน้ำตาลในเลือดเรียบร้อย")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["object_label"] = str(self.object)
        ctx["cancel_url"] = reverse_lazy("vitals:blood_sugar_list")
        return ctx


ANALYSIS_COOLDOWN_MINUTES = 15


class HealthAnalysisView(LoginRequiredMixin, View):
    template_name = "vitals/health_analysis.html"

    def _render(self, request, report=None, *, can_refresh=True):
        from django.shortcuts import render

        return render(request, self.template_name, {
            "report": report,
            "can_refresh": can_refresh,
            "ai_available": bool(get_openai_api_key()),
            "history": HealthAnalysisReport.objects.filter(user=request.user)[:5],
        })

    def get(self, request):
        report = HealthAnalysisReport.objects.filter(user=request.user).first()
        can_refresh = True
        if report:
            elapsed = timezone.now() - report.created_at
            can_refresh = elapsed >= timedelta(minutes=ANALYSIS_COOLDOWN_MINUTES)
        return self._render(request, report, can_refresh=can_refresh)

    def post(self, request):
        action = request.POST.get("action", "analyze")

        if action == "clear":
            deleted, _ = HealthAnalysisReport.objects.filter(user=request.user).delete()
            if deleted:
                messages.success(request, "ล้างผลการวิเคราะห์เรียบร้อย")
            else:
                messages.info(request, "ไม่มีข้อมูลการวิเคราะห์ให้ล้าง")
            return redirect("vitals:health_analysis")

        latest = HealthAnalysisReport.objects.filter(user=request.user).first()
        if latest:
            elapsed = timezone.now() - latest.created_at
            if elapsed < timedelta(minutes=ANALYSIS_COOLDOWN_MINUTES):
                wait = ANALYSIS_COOLDOWN_MINUTES - int(elapsed.total_seconds() // 60)
                messages.warning(
                    request,
                    f"กรุณารออีกประมาณ {wait} นาที ก่อนวิเคราะห์ใหม่",
                )
                return redirect("vitals:health_analysis")

        data, source = analyze_health(request.user)
        HealthAnalysisReport.objects.create(
            user=request.user,
            overall_summary=data["overall_summary"],
            analysis_data=data,
            source=source,
        )
        label = "AI" if source == "ai" else "ระบบอัตโนมัติ"
        messages.success(request, f"วิเคราะห์สุขภาพด้วย{label}เรียบร้อย")
        return redirect("vitals:health_analysis")


SESSION_CHAT_KEY = "health_assistant_chat"
SESSION_CHAT_LIMIT = 20


class AssistantAskView(LoginRequiredMixin, View):
    """รับคำถามจากปุ่ม AI ผู้ช่วย แล้วตอบเป็น JSON"""

    def post(self, request):
        if request.content_type and "application/json" in request.content_type:
            try:
                payload = json.loads(request.body.decode("utf-8") or "{}")
            except json.JSONDecodeError:
                return JsonResponse({"ok": False, "error": "คำถามไม่ถูกต้อง"}, status=400)
        else:
            payload = request.POST
        question = (payload.get("question") or "").strip()
        if not question:
            return JsonResponse({"ok": False, "error": "กรุณาพิมพ์คำถาม"}, status=400)
        if len(question) > MAX_QUESTION_LEN:
            question = question[:MAX_QUESTION_LEN]

        history = request.session.get(SESSION_CHAT_KEY) or []
        answer, source = answer_question(request.user, question, history)
        history.append({"role": "user", "content": question})
        history.append({"role": "assistant", "content": answer})
        request.session[SESSION_CHAT_KEY] = history[-SESSION_CHAT_LIMIT:]
        request.session.modified = True
        return JsonResponse({
            "ok": True,
            "answer": answer,
            "source": source,
        })
