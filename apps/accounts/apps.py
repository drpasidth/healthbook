from django.apps import AppConfig

class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"          # dotted path เต็มตามตำแหน่งไฟล์จริง
    verbose_name = "บัญชีผู้ใช้"      # ชื่อที่แสดงใน admin

    def ready(self):
        from . import signals  # noqa: F401  (ลงทะเบียน signal บันทึกการเข้าใช้งาน)
