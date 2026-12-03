from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .models import LoginLog


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


@receiver(user_logged_in)
def record_login(sender, request, user, **kwargs):
    """บันทึกประวัติการเข้าใช้งานทุกครั้งที่ล็อกอินสำเร็จ"""
    if request is None:
        return
    LoginLog.objects.create(
        user=user,
        username=user.get_username(),
        ip_address=_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:255],
    )
