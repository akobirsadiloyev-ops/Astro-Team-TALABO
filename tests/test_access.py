"""Bepul 1-test, darsdan keyingi bepul qayta test va «Pullik (demo)» oynasi (TZ «To'lov»)."""

import secrets

from django.urls import reverse
from django.utils import timezone

from accounts.demo import reset_demo
from accounts.models import Student
from learning import content
from learning.models import LearningPlan, LessonProgress
from proctoring.models import AuditLog
from skills import access
from skills.models import FreeRetest, SkillResult, TestAttempt

from .test_learning import MINI_RIGHT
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


class ServerGateTest(AccessBase):
    """Server tasdiqsiz pullik urinishni o'zi boshlamaydi (forma maydoni: demo_pay)."""

    def test_paid_start_without_confirmation_is_refused(self):
        self.run_test(self.excel)
        response = self.client.post(reverse("skills:test", args=["excel"]), {"action": "start"})
        self.assertRedirects(response, reverse("skills:test", args=["excel"]), fetch_redirect_response=False)
        self.assertEqual(self.attempts(self.excel), 1)
        self.assertContains(self.start_page(self.excel), "Demo rejimda bepul davom etish")
        self.assertFalse(AuditLog.objects.filter(action="pullik test (demo)").exists())

    def test_service_raises_without_confirmation(self):
        self.run_test(self.excel)
        with self.assertRaises(access.PaymentRequired):
            access.start(self.student, self.excel)
        self.assertEqual(self.attempts(self.excel), 1)
        _, how = access.start(self.student, self.excel, demo_confirmed=True)
        self.assertEqual((how.kind, self.attempts(self.excel)), (access.PAID, 2))

    def test_free_attempts_need_no_confirmation(self):
        self.client.post(reverse("skills:test", args=["excel"]), {"action": "start"})
        self.assertEqual(self.attempts(self.excel), 1)


class LessonFlowRetestTest(AccessBase):
    """Haqiqiy oqim: reja → mini dars (5 tadan 4 ta) → sertifikat → bitta bepul qayta test."""

    def setUp(self):
        super().setUp()
        reset_demo()
        self.client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        self.student = Student.objects.get(external_id="demo-dilnoza")

    def plan_and_pass(self, to="3", answers=MINI_RIGHT):
        with self.settings(ANTHROPIC_API_KEY=""):
            self.client.post(reverse("learning:plan_new"), {"skill": "excel", "to": to})
        plan = LearningPlan.objects.filter(student=self.student).first()
        row = plan.progress.get(lesson=content.MINI_LESSON_ID)
        self.client.post(reverse("learning:lesson", args=[row.pk]), answers)
        row.refresh_from_db()
        return row

    def test_tz_step5_demo_result_then_free_retest(self):
        # Dilnoza: demo natija Excel A2, urinish yo'q. Mini dars o'tilgach keyingi Excel testi qayta test, bepul.
        self.assertEqual(access.test_access(self.student, self.excel).kind, access.FREE_FIRST)
        row = self.plan_and_pass()
        self.assertEqual(row.score, 100)
        self.assertEqual(access.test_access(self.student, self.excel).kind, access.FREE_RETEST)
        self.client.post(reverse("skills:test", args=["excel"]), {"action": "start"})
        self.assertEqual(FreeRetest.objects.get().lesson, row)
        page = self.client.get(reverse("learning:certificate", args=[row.certificate_id]))
        self.assertContains(page, "bepul qayta testi ishlatilgan")
        self.assertNotContains(page, RETEST_BADGE)

    def test_failed_lesson_unlocks_nothing(self):
        row = self.plan_and_pass(answers={"q1": "4", "q2": "3", "q3": "0", "q4": "0", "q5": "0"})
        self.assertEqual((row.score, row.certificate_id), (40, ""))
        self.assertEqual(access.test_access(self.student, self.excel).kind, access.FREE_FIRST)
        self.assertNotContains(self.client.get(reverse("accounts:student_profile")), RETEST_BADGE)

    def test_badge_once_per_page(self):
        row = self.plan_and_pass()
        attempt = TestAttempt.objects.create(student=self.student, skill=self.excel, status=TestAttempt.STATUS_FINISHED)
        pages = {
            "profil": reverse("accounts:student_profile"),
            "natija": reverse("skills:result", args=[attempt.pk]),
            "dars": reverse("learning:lesson", args=[row.pk]),
            "sertifikat": reverse("learning:certificate", args=[row.certificate_id]),
        }
        for name, url in pages.items():
            html = self.client.get(url).content.decode()
            self.assertEqual(html.count(RETEST_BADGE), 1, name)

    def test_one_certificate_per_skill_and_target(self):
        first = self.plan_and_pass(to="3")
        second = self.plan_and_pass(to="3")  # yangi reja, shu maqsad: sertifikat berilmaydi
        self.assertNotEqual(first.plan_id, second.plan_id)
        self.assertIsNotNone(second.completed_at)
        self.assertEqual(second.certificate_id, "")
        self.assertEqual(list(access.unused_lessons(self.student, self.excel)), [first])
        page = self.client.get(reverse("learning:lesson", args=[second.pk]))
        self.assertContains(page, "sertifikat avval berilgan")
        self.assertContains(page, reverse("learning:certificate", args=[first.certificate_id]))
        plan_page = self.client.get(reverse("learning:plan", args=[second.plan_id]))
        self.assertContains(plan_page, reverse("learning:certificate", args=[first.certificate_id]))
        # Boshqa maqsad daraja (B2): o'z sertifikati va o'z bepul qayta testi.
        third = self.plan_and_pass(to="4")
        self.assertTrue(third.certificate_id)
        self.assertEqual(access.unused_lessons(self.student, self.excel).count(), 2)
