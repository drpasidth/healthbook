"""อ่าน/เขียนค่า OpenAI จาก DB หรือ environment"""

from __future__ import annotations

import os

from django.conf import settings as django_settings

from .models import SystemSetting

KEY_OPENAI_API_KEY = "openai_api_key"
KEY_OPENAI_MODEL = "openai_model"

DEFAULT_OPENAI_MODEL = "gpt-4o-mini"


def get_setting(key: str, default: str = "") -> str:
    row = SystemSetting.objects.filter(key=key).first()
    if row and row.value:
        return row.value
    return default


def set_setting(key: str, value: str, *, user=None) -> None:
    SystemSetting.objects.update_or_create(
        key=key,
        defaults={"value": value, "updated_by": user},
    )


def get_openai_api_key() -> str:
    db_key = get_setting(KEY_OPENAI_API_KEY)
    if db_key:
        return db_key
    return os.environ.get("OPENAI_API_KEY", "") or getattr(django_settings, "OPENAI_API_KEY", "") or ""


def get_openai_model() -> str:
    db_model = get_setting(KEY_OPENAI_MODEL)
    if db_model:
        return db_model
    return os.environ.get("OPENAI_MODEL", "") or getattr(
        django_settings, "OPENAI_MODEL", DEFAULT_OPENAI_MODEL
    ) or DEFAULT_OPENAI_MODEL


def mask_api_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "••••••••"
    return f"{'•' * 12}{key[-4:]}"
