"""Bepul 1-test, darsdan keyingi bepul qayta test va «Pullik (demo)» oynasi (TZ «To'lov»)."""

import secrets

from django.urls import reverse
from django.utils import timezone

from accounts.demo import reset_demo
from accounts.models import Student
from learning.models import LearningPlan, LessonProgress
from proctoring.models import AuditLog
from skills import access
from skills.models import FreeRetest, SkillResult, TestAttempt

from .test_test_flow import TestFlowBase

PAYWALL = "data-paywall"
RETEST_BADGE = "Bepul qayta test ochildi"


class AccessBase(TestFlowBase):
    def pass_lesson(self, skill, student=None, score=100, certificate=True):
        plan = LearningPlan.objects.create(student=student or self.student, skill=skill, to_level=3)
        return LessonProgress.objects.create(
            plan=plan, lesson="1-1", score=score, completed_at=timezone.now(),
            certificate_id=secrets.token_hex(16) if certificate else "",
        )

    def start_page(self, skill):
        return self.client.get(reverse("skills:test", args=[skill.code]))

    def attempts(self, skill):
        return TestAttempt.objects.filter(student=self.student, skill=skill).count()


class PaywallTest(AccessBase):
    def test_first_attempt_is_free_without_gate(self):
        page = self.start_page(self.excel)
        self.assertNotContains(page, PAYWALL)
        self.assertNotContains(page, "Pullik (demo)")
        self.assertContains(page, 'data-access="first"')
        self.assertContains(page, "Testni boshlash")
        self.start(self.excel)
        self.assertFalse(AuditLog.objects.filter(action="pullik test (demo)").exists())

    def test_gate_on_second_attempt_and_demo_continue(self):
        self.run_test(self.excel)
        page = self.start_page(self.excel)
        self.assertContains(page, PAYWALL)
        self.assertContains(page, "Pullik (demo)")
        self.assertContains(page, "Demo rejimda bepul davom etish")
        self.assertContains(page, 'name="demo_pay" value="1"')
        self.assertNotContains(page, "Testni boshlash")
        # Narx to'qilmaydi: pricing.py dagi qiymat ko'rsatiladi.
        self.assertContains(page, "Narx jamoa tomonidan belgilanadi")
        # Gate demo'ni to'xtatmaydi: tugma urinishni boshlaydi va jurnalga yoziladi.
        self.client.post(reverse("skills:test", args=["excel"]), {"action": "start", "demo_pay": "1"})
        self.assertEqual(self.attempts(self.excel), 2)
        log = AuditLog.objects.get(action="pullik test (demo)")
        self.assertIn("2-urinish", log.object)
        self.assertIn("Demo rejimda bepul davom etish", log.object)

    def test_gate_per_skill(self):
        self.run_test(self.excel)
        self.assertNotContains(self.start_page(self.electric), PAYWALL)

    def test_seeded_demo_result_is_not_an_attempt(self):
        reset_demo()
        self.client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        self.assertTrue(SkillResult.objects.filter(student__external_id="demo-dilnoza", skill=self.excel).exists())
        self.assertNotContains(self.start_page(self.excel), PAYWALL)

    def test_repeat_question_rules_unchanged_with_gate(self):
        first = self.run_test(self.excel)
        self.client.post(reverse("skills:test", args=["excel"]), {"action": "start", "demo_pay": "1"})
        second = TestAttempt.objects.filter(student=self.student, skill=self.excel).latest("started_at")
        self.assertNotEqual(first.pk, second.pk)
        seen = set(first.items.values_list("question_id", flat=True))
        self.assertFalse(seen & set(second.items.values_list("question_id", flat=True)))


class FreeRetestTest(AccessBase):
    def test_unlocks_once_and_is_used_once(self):
        self.run_test(self.excel)
        self.assertContains(self.start_page(self.excel), PAYWALL)
        lesson = self.pass_lesson(self.excel)

        profile = self.client.get(reverse("accounts:student_profile"))
        self.assertContains(profile, RETEST_BADGE)
        page = self.start_page(self.excel)
        self.assertContains(page, RETEST_BADGE)
        self.assertContains(page, 'data-access="retest"')
        self.assertNotContains(page, PAYWALL)

        self.run_test(self.excel)
        used = FreeRetest.objects.get()
        self.assertEqual(used.lesson, lesson)
        self.assertEqual(used.attempt, TestAttempt.objects.filter(student=self.student, skill=self.excel).latest("started_at"))
        self.assertTrue(AuditLog.objects.filter(action="bepul qayta test").exists())
        self.assertFalse(AuditLog.objects.filter(action="pullik test (demo)").exists())

        # Ishlatildi: endi yana pullik (demo), profilda belgi yo'q.
        self.assertContains(self.start_page(self.excel), PAYWALL)
        self.assertNotContains(self.client.get(reverse("accounts:student_profile")), RETEST_BADGE)
        self.client.post(reverse("skills:test", args=["excel"]), {"action": "start", "demo_pay": "1"})
        self.assertEqual(FreeRetest.objects.count(), 1)
        self.assertEqual(AuditLog.objects.filter(action="pullik test (demo)").count(), 1)

    def test_each_certificate_gives_one_retest(self):
        self.run_test(self.excel)
        self.pass_lesson(self.excel)
        self.pass_lesson(self.excel)
        self.run_test(self.excel)
        self.assertNotContains(self.start_page(self.excel), PAYWALL)
        self.run_test(self.excel)
        self.assertEqual(FreeRetest.objects.count(), 2)
        self.assertContains(self.start_page(self.excel), PAYWALL)

    def test_contract_requires_certificate_score_skill_and_student(self):
        self.run_test(self.excel)
        self.pass_lesson(self.excel, score=79)
        self.pass_lesson(self.excel, certificate=False)
        self.pass_lesson(self.electric)
        other = Student.objects.create(full_name="Boshqa Talaba", external_id="other")
        self.pass_lesson(self.excel, student=other)
        self.assertEqual(access.test_access(self.student, self.excel).kind, access.PAID)
        self.assertContains(self.start_page(self.excel), PAYWALL)

    def test_lesson_before_first_test_keeps_retest(self):
        # Natija ham, urinish ham yo'q: 1-test bepul, sertifikat keyingi urinishga saqlanadi.
        self.pass_lesson(self.excel)
        page = self.start_page(self.excel)
        self.assertContains(page, 'data-access="first"')
        self.assertContains(page, RETEST_BADGE)
        self.run_test(self.excel)
        self.assertEqual(FreeRetest.objects.count(), 0)
        self.assertEqual(access.test_access(self.student, self.excel).kind, access.FREE_RETEST)
        self.run_test(self.excel)
        self.assertEqual(FreeRetest.objects.count(), 1)
        self.assertEqual(access.test_access(self.student, self.excel).kind, access.PAID)

    def test_demo_story_retest_after_seeded_result(self):
        # Dilnoza: demo natija Excel A2, mini dars sertifikati, keyin qayta test bepul.
        SkillResult.objects.create(student=self.student, skill=self.excel, level=2, trust=65)
        lesson = self.pass_lesson(self.excel)
        self.assertContains(self.start_page(self.excel), 'data-access="retest"')
        self.run_test(self.excel)
        self.assertEqual(FreeRetest.objects.get().lesson, lesson)
        self.assertContains(self.start_page(self.excel), PAYWALL)

    def test_demo_reset_clears_usage(self):
        self.run_test(self.excel)
        self.pass_lesson(self.excel)
        self.run_test(self.excel)
        self.assertEqual(FreeRetest.objects.count(), 1)
        Student.objects.filter(pk=self.student.pk).update(is_demo=True)
        reset_demo()
        self.assertEqual(FreeRetest.objects.count(), 0)
