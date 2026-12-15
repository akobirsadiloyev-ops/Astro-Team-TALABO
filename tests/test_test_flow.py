import shutil
import tempfile
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from accounts.models import Student
from skills import scoring, services
from skills.models import Question, Skill, SkillResult, TestAttempt
from skills.seed import load_questions, normalize

from .helpers import correct_post, load_excel_bank


class LoaderTest(TestCase):
    def test_excel_format_is_normalized(self):
        item = normalize(
            {"id": "excel-16", "skill": "excel", "level": "B1", "text": "COUNTIF?", "options": ["a", "b", "c", "d"], "correct": 1, "followup": "?"}
        )
        self.assertEqual((item["level"], item["type"], item["time_limit"]), (3, "choice", 40))
        self.assertEqual(item["data"]["correct"], [1])
        self.assertEqual(item["data"]["options"][0], {"text": "a"})

    def test_repo_excel_bank(self):
        """seed/questions_excel.json: 30 ta savol, skill fayl nomidan olinadi."""
        warnings = load_questions()
        self.assertEqual(warnings, [])
        excel = Skill.objects.get(code="excel")
        levels = list(excel.questions.values_list("level", flat=True))
        self.assertEqual({lvl: levels.count(lvl) for lvl in set(levels)}, {1: 6, 2: 9, 3: 9, 4: 6})
        correct = "".join(str(q.data["correct"][0]) for q in excel.questions.order_by("code"))
        self.assertEqual(correct, "013211320203301113202233121300")
        self.assertTrue(all(q.type == "choice" for q in excel.questions.all()))

    def test_electric_file_loads_with_all_mechanics(self):
        load_questions([settings.SEED_DIR / "questions_electric.json"])
        electric = Skill.objects.get(code="electric")
        self.assertEqual(electric.questions.count(), 10)
        self.assertEqual(set(electric.questions.values_list("type", flat=True)), {"choice", "assign", "number"})
        self.assertEqual(Question.objects.get(code="electric-10").data["correct"], [0, 2])

    def test_full_excel_bank_has_no_warnings(self):
        load_questions([settings.SEED_DIR / "questions_electric.json"])
        self.assertEqual(load_excel_bank(), [])
        self.assertEqual(Skill.objects.get(code="excel").questions.count(), 30)

    def test_excel_file_with_other_skill_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "questions_excel.json"
            shutil.copy(settings.SEED_DIR / "questions_electric.json", path)
            warnings = load_questions([path])
        self.assertIn("questions_excel.json ichida excel savoli yo'q (10 ta electric).", warnings)
        self.assertTrue(any(w.startswith("Excel: savol banki to'liq emas") for w in warnings))


class TestFlowBase(TestCase):
    def setUp(self):
        load_excel_bank()
        load_questions([settings.SEED_DIR / "questions_electric.json"])
        self.client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        self.student = Student.objects.get(external_id="demo-dilnoza")
        self.excel = Skill.objects.get(code="excel")
        self.electric = Skill.objects.get(code="electric")

    def start(self, skill):
        # Pullik urinishda talaba «Demo rejimda bepul davom etish» ni bosadi (forma maydoni demo_pay).
        # Bepul urinishda bu maydon e'tiborsiz qoladi. Tasdiqsiz holat: tests/test_access.py
        self.client.post(reverse("skills:test", args=[skill.code]), {"action": "start", "demo_pay": "1"})
        return TestAttempt.objects.filter(student=self.student, skill=skill).latest("started_at")

    def answer_current(self, skill, correct=True):
        url = reverse("skills:test", args=[skill.code])
        page = self.client.get(url)
        item = page.context["item"]
        data = correct_post(item.question) if correct else {}
        self.client.post(url, {"action": "next", "order": item.order, **data})
        return item

    def run_test(self, skill, correct=True):
        attempt = self.start(skill)
        for _ in range(scoring.QUESTIONS_PER_TEST):
            self.answer_current(skill, correct)
        attempt.refresh_from_db()
        return attempt


class TestFlowTest(TestFlowBase):
    def test_ten_random_questions_by_level_plan(self):
        attempt = self.start(self.excel)
        levels = list(attempt.items.values_list("question__level", flat=True))
        self.assertEqual(len(levels), 10)
        self.assertEqual({lvl: levels.count(lvl) for lvl in set(levels)}, scoring.LEVEL_PLAN)

    def test_excel_retest_does_not_repeat_questions(self):
        seen = []
        for _ in range(3):
            attempt = self.run_test(self.excel)
            seen.append(set(attempt.items.values_list("question_id", flat=True)))
        self.assertEqual(len(seen[0] | seen[1] | seen[2]), 30)
        # Bank tugagach savollar qayta aralashadi, test baribir tuziladi.
        fourth = self.run_test(self.excel)
        self.assertEqual(fourth.items.count(), 10)

    def test_full_correct_electric_run(self):
        attempt = self.run_test(self.electric)
        self.assertEqual(attempt.status, TestAttempt.STATUS_FINISHED)
        self.assertEqual(attempt.points, 25)
        self.assertEqual(attempt.level, 4)
        self.assertIsNone(attempt.interview_score)
        self.assertEqual(attempt.trust, 20)
        result = SkillResult.objects.get(student=self.student, skill=self.electric)
        self.assertEqual((result.level, result.trust, result.is_proctored, result.attempt_id), (4, 20, False, attempt.pk))
        page = self.client.get(reverse("skills:result", args=[attempt.pk]))
        self.assertContains(page, "AI suhbat o&#x27;tkazilmadi: AI ulanmagan")
        self.assertNotContains(page, "keyingi bosqich")

    def test_all_wrong_gives_no_level(self):
        attempt = self.run_test(self.excel, correct=False)
        self.assertEqual(attempt.points, 0)
        self.assertIsNone(attempt.level)
        self.assertIsNone(SkillResult.objects.get(student=self.student, skill=self.excel).level)

    def test_third_tab_exit_cancels_test(self):
        attempt = self.start(self.excel)
        url = reverse("skills:tab_exit", args=["excel"])
        self.assertEqual(self.client.post(url).json()["status"], "test")
        self.assertEqual(self.client.post(url).json()["status"], "test")
        data = self.client.post(url).json()
        self.assertEqual((data["status"], data["tab_exits"]), ("cancelled", 3))
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, TestAttempt.STATUS_CANCELLED)
        self.assertFalse(SkillResult.objects.filter(student=self.student, skill=self.excel).exists())
        self.assertContains(self.client.get(reverse("skills:result", args=[attempt.pk])), "Test bekor qilindi")

    def test_tab_exits_lower_trust(self):
        attempt = self.start(self.electric)
        self.client.post(reverse("skills:tab_exit", args=["electric"]))
        for _ in range(scoring.QUESTIONS_PER_TEST):
            self.answer_current(self.electric)
        attempt.refresh_from_db()
        self.assertEqual((attempt.tab_exits, attempt.trust), (1, 10))

    def test_expired_question_gets_zero(self):
        attempt = self.start(self.excel)
        url = reverse("skills:test", args=["excel"])
        item = self.client.get(url).context["item"]
        item.shown_at -= timedelta(seconds=item.question.time_limit + scoring.TIME_GRACE_SECONDS + 1)
        item.save()
        self.client.post(url, {"action": "next", "order": item.order, **correct_post(item.question)})
        item.refresh_from_db()
        self.assertEqual(item.score, 0)
        self.assertEqual(attempt.items.filter(answered_at__isnull=True).count(), 9)

    def test_browser_timeout_flag_gives_zero(self):
        self.start(self.excel)
        url = reverse("skills:test", args=["excel"])
        item = self.client.get(url).context["item"]
        self.client.post(url, {"action": "next", "order": item.order, "timeout": "1", **correct_post(item.question)})
        item.refresh_from_db()
        self.assertEqual(item.score, 0)

    def test_stale_answer_is_ignored(self):
        attempt = self.start(self.excel)
        url = reverse("skills:test", args=["excel"])
        first = self.answer_current(self.excel)
        self.client.post(url, {"action": "next", "order": first.order, **correct_post(first.question)})
        self.assertEqual(attempt.items.filter(answered_at__isnull=False).count(), 1)

    def test_correct_answer_never_reaches_browser(self):
        self.start(self.electric)
        url = reverse("skills:test", args=["electric"])
        for _ in range(scoring.QUESTIONS_PER_TEST):
            page = self.client.get(url)
            html = page.content.decode()
            question = page.context["question"]
            for secret in ('"correct"', '"answer"', '"tolerance"', "correct", "tolerance"):
                self.assertNotIn(secret, html)
            if question.followup:
                self.assertNotIn(question.followup[:40], html)
            self.answer_current(self.electric)

    def test_public_data_has_no_answers(self):
        load_questions([settings.SEED_DIR / "questions_electric.json"])
        for question in Question.objects.all():
            public = services.public_data(question)
            flat = repr(public)
            for key in ("correct", "answer", "value", "tolerance", "followup"):
                self.assertNotIn(f"'{key}'", flat, question.code)

    def test_other_students_result_is_404(self):
        attempt = self.run_test(self.electric)
        self.client.post(reverse("accounts:student_logout"))
        self.client.post(reverse("accounts:student_login"), {"person": "demo-madina"})
        self.assertEqual(self.client.get(reverse("skills:result", args=[attempt.pk])).status_code, 404)

    def test_incomplete_bank_does_not_start(self):
        Question.objects.filter(skill=self.excel, level=4).delete()
        page = self.client.get(reverse("skills:test", args=["excel"]))
        self.assertContains(page, "Savol banki hali to'liq emas")
        self.client.post(reverse("skills:test", args=["excel"]), {"action": "start"})
        self.assertFalse(TestAttempt.objects.filter(student=self.student, skill=self.excel).exists())

    def test_profile_shows_tests(self):
        page = self.client.get(reverse("accounts:student_profile"))
        self.assertContains(page, reverse("skills:test", args=["excel"]))
        self.assertContains(page, reverse("skills:test", args=["electric"]))
