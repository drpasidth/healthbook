from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView

from apps.nutrition.blood_pressure_advice import get_blood_pressure_advice
from apps.nutrition.blood_sugar_advice import get_blood_sugar_food_advice
from apps.nutrition.knowledge import get_knowledge_context
from apps.vitals.models import BloodPressure, BloodSugar


class BloodSugarFoodAdviceView(LoginRequiredMixin, TemplateView):
    template_name = "nutrition/blood_sugar_foods.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        latest = BloodSugar.objects.filter(user=self.request.user).first()
        latest_glucose = latest.glucose_mg_dl if latest else None
        ctx["food_advice"] = get_blood_sugar_food_advice(latest_glucose=latest_glucose)
        ctx["latest_bs"] = latest
        return ctx


class BloodPressureAdviceView(LoginRequiredMixin, TemplateView):
    template_name = "nutrition/blood_pressure_advice.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        latest = BloodPressure.objects.filter(user=self.request.user).first()
        latest_systolic = latest.systolic if latest else None
        latest_diastolic = latest.diastolic if latest else None
        ctx["bp_advice"] = get_blood_pressure_advice(
            latest_systolic=latest_systolic,
            latest_diastolic=latest_diastolic,
        )
        ctx["latest_bp"] = latest
        return ctx


class KnowledgeView(LoginRequiredMixin, TemplateView):
    template_name = "nutrition/knowledge.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(get_knowledge_context(user=self.request.user))
        return ctx
