from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.vitals.models import BloodPressure, BloodSugar, BloodSugarContext

User = get_user_model()


class AssistantAskTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ask_user", password="pass12345")

    def test_login_required(self):
        response = self.client.post(reverse("vitals:assistant_ask"), {"question": "FBS คืออะไร"})
        self.assertEqual(response.status_code, 302)

    def test_empty_question(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("vitals:assistant_ask"),
            data="{}",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_answers_fbs_question(self):
        self.client.force_login(self.user)
        BloodSugar.objects.create(
            user=self.user,
            glucose_mg_dl=118,
            context=BloodSugarContext.FASTING,
            measured_at=timezone.now(),
        )
        BloodPressure.objects.create(
            user=self.user,
            systolic=118,
            diastolic=76,
            measured_at=timezone.now(),
        )
        response = self.client.post(
            reverse("vitals:assistant_ask"),
            data='{"question": "FBS ของฉันสูงไหม"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertIn("118", payload["answer"])
        self.assertIn(payload["source"], ("ai", "rules"))

    def _ask(self, question: str):
        return self.client.post(
            reverse("vitals:assistant_ask"),
            data=f'{{"question": "{question}"}}',
            content_type="application/json",
        )

    @patch("apps.vitals.assistant.get_openai_api_key", return_value="")
    def test_answers_food_question(self, _mock_key):
        self.client.force_login(self.user)
        response = self._ask("กินอะไรลดน้ำตาล")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["source"], "rules")
        self.assertIn("อาหารสำหรับควบคุมน้ำตาล", payload["answer"])
        self.assertIn("อาหารที่แนะนำ", payload["answer"])
        self.assertIn("ควรหลีกเลี่ยง", payload["answer"])

    @patch("apps.vitals.assistant.get_openai_api_key", return_value="")
    def test_answers_bp_food_question(self, _mock_key):
        self.client.force_login(self.user)
        response = self._ask("อาหารลดความดันมีอะไรบ้าง")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertIn("อาหารสำหรับควบคุมความดัน", payload["answer"])
        self.assertIn("โซเดียม", payload["answer"])

    @patch("apps.vitals.assistant.get_openai_api_key", return_value="")
    def test_answers_medicine_question(self, _mock_key):
        self.client.force_login(self.user)
        response = self._ask("ยา metformin ทำงานอย่างไร")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertIn("Metformin", payload["answer"])
        self.assertIn("ห้ามเริ่ม", payload["answer"])

    @patch("apps.vitals.assistant.get_openai_api_key", return_value="")
    def test_answers_herb_question(self, _mock_key):
        self.client.force_login(self.user)
        response = self._ask("สมุนไพรอะไรช่วยลดน้ำตาล")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertIn("มะระ", payload["answer"])
        self.assertIn("สมุนไพร", payload["answer"])

    def test_widget_on_dashboard(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("vitals:dashboard"))
        self.assertContains(response, "AI ผู้ช่วยสุขภาพ")
        self.assertContains(response, "aiFab")
        self.assertContains(response, "กินอะไรลดน้ำตาล")
        self.assertContains(response, "ยา metformin")
        self.assertContains(response, "อาหารลดความดัน")
