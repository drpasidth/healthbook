from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import ConsentRecord, LoginLog, SystemSetting, User


@admin.register(User)
class HealthbookUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("ข้อมูลสุขภาพ/โปรไฟล์", {
            "fields": (
                "birth_date", "sex", "address", "marital_status",
                "income_range", "education_level", "height_cm", "activity_level",
                "daily_calorie_goal", "daily_protein_goal_g",
            ),
        }),
    )
    list_display = ("username", "email", "first_name", "last_name", "sex", "is_staff")


@admin.register(ConsentRecord)
class ConsentRecordAdmin(admin.ModelAdmin):
    list_display = ("user", "consent_type", "version", "accepted_at", "ip_address")
    list_filter = ("consent_type", "version")
    search_fields = ("user__username", "user__email")
    readonly_fields = ("accepted_at",)


@admin.register(LoginLog)
class LoginLogAdmin(admin.ModelAdmin):
    list_display = ("username", "logged_in_at", "ip_address", "user_agent")
    list_filter = ("logged_in_at",)
    search_fields = ("username", "ip_address")
    readonly_fields = ("user", "username", "logged_in_at", "ip_address", "user_agent")
    date_hierarchy = "logged_in_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(SystemSetting)
class SystemSettingAdmin(admin.ModelAdmin):
    list_display = ("key", "updated_at", "updated_by")
    search_fields = ("key",)
    readonly_fields = ("updated_at",)
