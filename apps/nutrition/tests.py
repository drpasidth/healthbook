from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.nutrition.knowledge import classify_bmi, classify_bp, classify_fbs
from apps.vitals.models import BloodPressure, BloodSugar, BloodSugarContext, WeightLog

User = get_user_model()


class KnowledgePageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="knowledge_user",
            password="pass12345",
            height_cm=Decimal("170.0"),
        )

    def test_login_required(self):
        response = self.client.get(reverse("vitals:knowledge"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_page_shows_reference_charts_and_remedies(self):
        self.client.force_login(self.user)
        BloodSugar.objects.create(
            user=self.user,
            glucose_mg_dl=118,
            context=BloodSugarContext.FASTING,
            measured_at=timezone.now(),
        )
        BloodPressure.objects.create(
            user=self.user,
            systolic=136,
            diastolic=86,
            measured_at=timezone.now(),
        )
        WeightLog.objects.create(
            user=self.user,
            weight_kg=Decimal("78.00"),
            measured_at=timezone.now(),
        )

        response = self.client.get(reverse("vitals:knowledge"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "แผนภูมิน้ำตาลขณะอดอาหาร")
        self.assertContains(response, "ยาที่ใช้ลด FBS")
        self.assertContains(response, "Metformin")
        self.assertContains(response, "มะระขี้นก")
        self.assertContains(response, "แผนภูมิความดันโลหิต")
        self.assertContains(response, "แผนภูมิ BMI")
        self.assertContains(response, "118")
        self.assertContains(response, "136/86")
        self.assertContains(response, "ความรู้")
        self.assertContains(response, "ซิสโตลิก (ตัวบน)")
        self.assertContains(response, "ไดแอสโตลิก (ตัวล่าง)")
        self.assertContains(response, 'id="bpHistoryChart"')
        self.assertContains(response, 'id="bmiHistoryChart"')
        self.assertContains(response, "chart.js")

    def test_classifiers(self):
        self.assertEqual(classify_fbs(88)["key"], "normal")
        self.assertEqual(classify_fbs(118)["key"], "prediabetes")
        self.assertEqual(classify_fbs(140)["key"], "diabetes")
        self.assertEqual(classify_bp(118, 76)["key"], "normal")
        self.assertEqual(classify_bp(136, 86)["key"], "stage1")
        self.assertEqual(classify_bp(190, 122)["key"], "crisis")
        self.assertEqual(classify_bmi(21.2)["key"], "normal")
        self.assertEqual(classify_bmi(27.0)["key"], "obese1")
