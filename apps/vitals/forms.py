from django import forms
from django.utils import timezone

from .models import BloodPressure, WeightLog, BloodSugar, BloodSugarContext

_INPUT = {"class": "form-control"}


class MeasuredAtMixin:
    """Default measured_at to now; use datetime-local widget."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["measured_at"].widget = forms.DateTimeInput(
            attrs={**_INPUT, "type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        )
        self.fields["measured_at"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S"]
        if self.instance.pk and self.instance.measured_at:
            local_dt = timezone.localtime(self.instance.measured_at)
            self.initial["measured_at"] = local_dt.strftime("%Y-%m-%dT%H:%M")
        elif not self.initial.get("measured_at"):
            now = timezone.localtime()
            self.initial["measured_at"] = now.strftime("%Y-%m-%dT%H:%M")

    def clean_measured_at(self):
        value = self.cleaned_data["measured_at"]
        if value and timezone.is_naive(value):
            value = timezone.make_aware(value, timezone.get_current_timezone())
        return value


class BloodPressureForm(MeasuredAtMixin, forms.ModelForm):
    class Meta:
        model = BloodPressure
        fields = ("systolic", "diastolic", "pulse", "measured_at", "note")
        widgets = {
            "systolic": forms.NumberInput(attrs={**_INPUT, "placeholder": "120", "min": 50, "max": 300}),
            "diastolic": forms.NumberInput(attrs={**_INPUT, "placeholder": "80", "min": 30, "max": 200}),
            "pulse": forms.NumberInput(attrs={**_INPUT, "placeholder": "72", "min": 20, "max": 250}),
            "note": forms.TextInput(attrs={**_INPUT, "placeholder": "หมายเหตุ (ถ้ามี)"}),
        }
        labels = {
            "systolic": "Systolic (mmHg)",
            "diastolic": "Diastolic (mmHg)",
            "pulse": "ชีพจร (bpm)",
            "measured_at": "วันเวลาที่วัด",
            "note": "หมายเหตุ",
        }

    def clean(self):
        cleaned = super().clean()
        systolic = cleaned.get("systolic")
        diastolic = cleaned.get("diastolic")
        if systolic is not None and diastolic is not None and systolic <= diastolic:
            raise forms.ValidationError("ค่า systolic ต้องมากกว่า diastolic")
        return cleaned


class WeightLogForm(MeasuredAtMixin, forms.ModelForm):
    class Meta:
        model = WeightLog
        fields = ("weight_kg", "body_fat_percent", "measured_at", "note")
        widgets = {
            "weight_kg": forms.NumberInput(attrs={**_INPUT, "placeholder": "65.0", "step": "0.1", "min": "2"}),
            "body_fat_percent": forms.NumberInput(attrs={**_INPUT, "placeholder": "20.0", "step": "0.1", "min": "1", "max": "70"}),
            "note": forms.TextInput(attrs={**_INPUT, "placeholder": "หมายเหตุ (ถ้ามี)"}),
        }
        labels = {
            "weight_kg": "น้ำหนัก (kg)",
            "body_fat_percent": "% ไขมันในร่างกาย",
            "measured_at": "วันเวลาที่วัด",
            "note": "หมายเหตุ",
        }


class BloodSugarForm(MeasuredAtMixin, forms.ModelForm):
    class Meta:
        model = BloodSugar
        fields = ("glucose_mg_dl", "context", "measured_at", "note")
        widgets = {
            "glucose_mg_dl": forms.NumberInput(attrs={**_INPUT, "placeholder": "100", "min": 20, "max": 600}),
            "context": forms.Select(attrs=_INPUT),
            "note": forms.TextInput(attrs={**_INPUT, "placeholder": "หมายเหตุ (ถ้ามี)"}),
        }
        labels = {
            "glucose_mg_dl": "น้ำตาลในเลือด (mg/dL)",
            "context": "ช่วงเวลาที่วัด",
            "measured_at": "วันเวลาที่วัด",
            "note": "หมายเหตุ",
        }
