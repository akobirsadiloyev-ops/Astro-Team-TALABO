"""Qayta test qoidasi: 1-test bepul, keyingisi «Pullik (demo)», mini dars o'tilsa bitta bepul qayta test."""

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.demo import reset_demo
from accounts.models import Student
from learning import content
from learning.models import LearningPlan
from proctoring.models import AuditLog
from skills import retest, scoring
from skills import services as skill_services
from skills.models import Skill, TestAttempt

from .test_learning import MINI_RIGHT

TEST_URL = reverse("skills:test", args=["excel"])


@override_settings(ANTHROPIC_API_KEY="")
class RetestTests(TestCase):
    def setUp(self):
        reset_demo()
        self.excel = Skill.objects.get(code="excel")

    def login(self, external_id):
        self.client.post(reverse("accounts:student_login"), {"person": external_id})
        return Student.objects.get(external_id=external_id)

    def start(self, **extra):
        return self.client.post(TEST_URL, {"action": "start", **extra})

    def finish(self, attempt, correct=True):
        now = timezone.now()
        attempt.items.update(shown_at=now, answered_at=now, score=1.0 if correct else 0.0)
        return skill_services.finalize(attempt)

    def pass_mini_lesson(self, answers=MINI_RIGHT):
        self.client.post(reverse("learning:plan_new"), {"skill": "excel", "to": "3"})
        row = LearningPlan.objects.filter(student__external_id=self.external_id).first().progress.get(lesson=content.MINI_LESSON_ID)
        self.client.post(reverse("learning:lesson", args=[row.pk]), answers)
        row.refresh_from_db()
        return row

    def test_first_test_is_free(self):
        jasur = self.login("demo-jasur")  # Excel natijasi yo'q
        self.assertEqual(retest.gate(jasur, self.excel).kind, retest.FIRST)
        self.assertContains(self.client.get(TEST_URL), "1-test bepul")
        self.start()
        self.assertEqual(TestAttempt.objects.filter(student=jasur, skill=self.excel).count(), 1)

    def test_second_test_needs_paid_demo_confirmation(self):
        jasur = self.login("demo-jasur")
        self.finish(retest.start_attempt(jasur, self.excel))
        response = self.start()
        self.assertRedirects(response, TEST_URL + "?pullik=1", fetch_redirect_response=False)
        self.assertEqual(TestAttempt.objects.filter(student=jasur).count(), 1)
        page = self.client.get(TEST_URL + "?pullik=1")
        self.assertContains(page, "Pullik (demo)")
        self.assertContains(page, 'id="paid-dialog"')
        self.assertContains(page, "pul yechilmaydi")
        self.assertContains(page, 'name="demo_paid" value="1"')
        self.start(demo_paid="1")
        self.assertEqual(TestAttempt.objects.filter(student=jasur).count(), 2)
        self.assertTrue(AuditLog.objects.filter(action="pullik urinish (demo)").exists())

    def test_service_refuses_unconfirmed_paid_attempt(self):
        jasur = Student.objects.get(external_id="demo-jasur")
        self.finish(retest.start_attempt(jasur, self.excel))
        with self.assertRaises(retest.PaymentRequired):
            retest.start_attempt(jasur, self.excel)

    def test_demo_result_counts_as_previous_test(self):
        dilnoza = self.login("demo-dilnoza")  # demo Excel A2 bor, urinish yo'q
        self.assertEqual(retest.gate(dilnoza, self.excel).kind, retest.PAID)
        self.assertContains(self.client.get(TEST_URL), "Qayta test pullik")

    def test_mini_lesson_unlocks_one_free_retest(self):
        self.external_id = "demo-dilnoza"
        dilnoza = self.login(self.external_id)
        row = self.pass_mini_lesson()
        self.assertTrue(row.certificate_id)
        gate = retest.gate(dilnoza, self.excel)
        self.assertEqual((gate.kind, gate.lesson), (retest.RETEST, row))
        page = self.client.get(TEST_URL)
        self.assertContains(page, "Bepul qayta test ochildi")
        self.assertContains(page, "Bepul qayta testni boshlash")
        self.assertContains(self.client.get(reverse("accounts:student_profile")), "Bepul qayta test ochildi")
        self.assertContains(self.client.get(reverse("learning:certificate", args=[row.certificate_id])), "Bepul qayta test ochildi")

        self.start()  # tasdiqsiz: bepul
        attempt = TestAttempt.objects.get(student=dilnoza, skill=self.excel)
        row.refresh_from_db()
        self.assertEqual(row.retest_attempt, attempt)
        self.assertIsNotNone(row.retest_used_at)
        self.assertTrue(AuditLog.objects.filter(action="bepul qayta test").exists())

        # Ball va darajani odatdagi kod hisoblaydi.
        attempt = self.finish(attempt)
        self.assertEqual(attempt.points, scoring.MAX_POINTS)
        self.assertEqual(attempt.level, 4)
        result = self.client.get(reverse("skills:result", args=[attempt.pk]))
        self.assertContains(result, "Bepul qayta test")
        self.assertNotContains(result, "Bepul qayta test ochildi")
        self.assertContains(self.client.get(reverse("learning:certificate", args=[row.certificate_id])), "Bepul qayta test ishlatilgan")

        # Bir marta ishlatiladi: keyingisi yana pullik.
        self.assertEqual(retest.gate(dilnoza, self.excel).kind, retest.PAID)
        response = self.start()
        self.assertRedirects(response, TEST_URL + "?pullik=1", fetch_redirect_response=False)
        self.assertEqual(TestAttempt.objects.filter(student=dilnoza).count(), 1)

    def test_failed_mini_lesson_unlocks_nothing(self):
        self.external_id = "demo-dilnoza"
        dilnoza = self.login(self.external_id)
        row = self.pass_mini_lesson({**MINI_RIGHT, "q1": "0", "q2": "0"})
        self.assertEqual(row.score, 60)
        self.assertEqual(retest.gate(dilnoza, self.excel).kind, retest.PAID)

    def test_other_students_certificate_does_not_unlock(self):
        self.external_id = "demo-dilnoza"
        self.login(self.external_id)
        self.pass_mini_lesson()
        sardor = Student.objects.get(external_id="demo-sardor")
        self.assertEqual(retest.gate(sardor, self.excel).kind, retest.PAID)

    def test_result_page_shows_open_retest(self):
        self.external_id = "demo-jasur"
        jasur = self.login(self.external_id)
        attempt = self.finish(retest.start_attempt(jasur, self.excel), correct=False)
        self.pass_mini_lesson()
        page = self.client.get(reverse("skills:result", args=[attempt.pk]))
        self.assertContains(page, "Bepul qayta test ochildi")
        self.assertFalse(retest.was_free_retest(attempt))
