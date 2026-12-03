from django.contrib import admin

from .models import BloodPressure, BloodSugar, HealthAnalysisReport, WeightLog


@admin.register(HealthAnalysisReport)
class HealthAnalysisReportAdmin(admin.ModelAdmin):
    list_display = ("user", "source", "created_at")
    list_filter = ("source",)
    search_fields = ("user__username", "overall_summary")
    readonly_fields = ("created_at",)
