from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.accounts.ai_config import get_openai_api_key, get_openai_model, mask_api_key
from apps.accounts.models import SystemSetting

User = get_user_model()


class OpenAISettingsAccessTests(TestCase):
    def setUp(self):
        self.url = reverse("accounts:system_settings")
        self.user = User.objects.create_user(username="member", password="pass12345")
        self.admin = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="pass12345",
        )

    def test_login_required(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_regular_user_forbidden(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_regular_user_cannot_post(self):
        self.client.force_login(self.user)
        response = self.client.post(
            self.url,
            {"openai_api_key": "sk-should-not-save", "openai_model": "gpt-4o-mini"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(SystemSetting.objects.filter(key="openai_api_key").exists())

    def test_superuser_can_open_settings(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ตั้งค่า OpenAI")
        self.assertContains(response, "OpenAI API Key")

    def test_superuser_can_save_key(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            self.url,
            {"openai_api_key": "sk-testkey-abcdef", "openai_model": "gpt-4o-mini"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(get_openai_api_key(), "sk-testkey-abcdef")
        self.assertEqual(get_openai_model(), "gpt-4o-mini")

    def test_mask_api_key(self):
        self.assertEqual(mask_api_key("sk-abcdefghijklmnop"), "••••••••••••mnop")


class OpenAISettingsButtonTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="member", password="pass12345")
        self.admin = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="pass12345",
        )

    def test_regular_user_does_not_see_settings_button(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("vitals:dashboard"))
        self.assertNotContains(response, 'id="aiOpenaiSettings"')
        self.assertNotContains(response, "ตั้งค่า OpenAI")

    def test_superuser_sees_settings_button(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("vitals:dashboard"))
        self.assertContains(response, 'id="aiOpenaiSettings"')
        self.assertContains(response, "ตั้งค่า OpenAI")
        self.assertContains(response, reverse("accounts:system_settings"))


class AdminButtonAndLoginLogTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="member", password="pass12345")
        self.admin = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="pass12345",
        )

    def test_superuser_sees_admin_button(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("vitals:dashboard"))
        self.assertContains(response, 'class="btn btn-sm btn-primary admin-link"')
        self.assertContains(response, reverse("admin:index"))

    def test_regular_user_does_not_see_admin_button(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("vitals:dashboard"))
        self.assertNotContains(response, "admin-link")

    def test_login_is_recorded(self):
        from apps.accounts.models import LoginLog

        response = self.client.post(
            reverse("accounts:login"),
            {"username": "member", "password": "pass12345"},
            HTTP_USER_AGENT="TestBrowser/1.0",
            REMOTE_ADDR="203.0.113.7",
        )
        self.assertEqual(response.status_code, 302)
        log = LoginLog.objects.get()
        self.assertEqual(log.user, self.user)
        self.assertEqual(log.username, "member")
        self.assertEqual(log.ip_address, "203.0.113.7")
        self.assertEqual(log.user_agent, "TestBrowser/1.0")

    def test_failed_login_is_not_recorded(self):
        from apps.accounts.models import LoginLog

        self.client.post(
            reverse("accounts:login"),
            {"username": "member", "password": "wrong"},
        )
        self.assertFalse(LoginLog.objects.exists())

    def test_admin_can_view_login_log(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("admin:accounts_loginlog_changelist"))
        self.assertEqual(response.status_code, 200)
