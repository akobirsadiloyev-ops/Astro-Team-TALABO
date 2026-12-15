"""/holat/: faqat haqiqiy foydalanuvchilar, bazadan sanaladi; JSON monitoring; sir chiqmaydi."""

from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import status
from accounts.demo import reset_demo
from accounts.models import Student
from feedback.models import Feedback
from skills.models import Skill, TestAttempt

SECRET = "sk-ant-test-SIR-123"
URL = reverse("accounts:status")


class StatusTest(TestCase):
    def setUp(self):
        reset_demo()  # demo odamlar va urinishlar bo'lsa ham sanalmasligi kerak
        excel = Skill.objects.get(code="excel")
        demo = Student.objects.get(external_id="demo-dilnoza")
        TestAttempt.objects.create(student=demo, skill=excel, status=TestAttempt.STATUS_FINISHED)
        Feedback.objects.create(student=demo, rating=1)

        self.real = [Student.objects.create(full_name=f"Sinovchi {i}", is_demo=False) for i in range(3)]
        statuses = [TestAttempt.STATUS_FINISHED, TestAttempt.STATUS_FINISHED, TestAttempt.STATUS_CANCELLED]
        for student, st in zip(self.real, statuses):
            attempt = TestAttempt.objects.create(student=student, skill=excel, status=st, finished_at=timezone.now())
        Feedback.objects.create(student=self.real[0], rating=5, comment="Maxfiy izoh matni")
        Feedback.objects.create(student=self.real[1], rating=4, attempt=attempt)

    def test_counts_only_real_users(self):
        data = self.client.get(URL, {"format": "json"}).json()
        c = data["real_users"]
        self.assertEqual(c["students"], 3)
        self.assertEqual((c["tests_started"], c["tests_finished"], c["completion_percent"]), (3, 2, 67))
        self.assertEqual((c["feedback_count"], c["feedback_avg"]), (2, 4.5))
        self.assertEqual(c["vacancies_active"], 0)
        self.assertEqual(c["employers"], 0)

    def test_counts_follow_the_database(self):
        Student.objects.create(full_name="Yana bir", is_demo=False)
        self.assertEqual(self.client.get(URL, {"format": "json"}).json()["real_users"]["students"], 4)

    def test_empty_database_has_no_invented_numbers(self):
        TestAttempt.objects.all().delete()
        Feedback.objects.all().delete()
        c = self.client.get(URL, {"format": "json"}).json()["real_users"]
        self.assertIsNone(c["completion_percent"])
        self.assertIsNone(c["feedback_avg"])

    def test_html_page(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Haqiqiy foydalanuvchilar")
        self.assertContains(response, "67%")
        self.assertContains(response, "4,5")
        self.assertContains(response, "2 / 3 boshlangan test")

    @override_settings(ANTHROPIC_API_KEY=SECRET, AI_MODEL="claude-sonnet-5-5")
    def test_no_secrets_or_personal_data(self):
        for params in ({}, {"format": "json"}):
            with self.subTest(params=params):
                body = self.client.get(URL, params).content.decode()
                self.assertNotIn(SECRET, body)
                self.assertNotIn("SECRET_KEY", body)
                self.assertNotIn("Sinovchi", body)
                self.assertNotIn("Dilnoza", body)
                self.assertNotIn("Maxfiy izoh", body)
        data = self.client.get(URL, {"format": "json"}).json()
        self.assertEqual(data["ai"], {"configured": True, "model": "claude-sonnet-5-5"})

    @override_settings(ANTHROPIC_API_KEY="")
    def test_json_fields(self):
        response = self.client.get(URL, {"format": "json"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["database"], "ok")
        self.assertFalse(data["ai"]["configured"])
        self.assertEqual(data["identity_provider"], {"name": "OneID (demo)", "demo": True})
        self.assertTrue(data["version"])
        self.assertIn("server_time", data)

    def test_database_failure_gives_503(self):
        with mock.patch.object(status, "check_database", return_value=False):
            json_response = self.client.get(URL, {"format": "json"})
            html_response = self.client.get(URL)
        self.assertEqual(json_response.status_code, 503)
        self.assertFalse(json_response.json()["ok"])
        self.assertIsNone(json_response.json()["real_users"])
        self.assertEqual(html_response.status_code, 503)

    def test_version_without_git(self):
        status.app_version.cache_clear()
        try:
            with mock.patch("accounts.status.subprocess.run", side_effect=FileNotFoundError):
                self.assertEqual(status.app_version(), "noma'lum")
        finally:
            status.app_version.cache_clear()
