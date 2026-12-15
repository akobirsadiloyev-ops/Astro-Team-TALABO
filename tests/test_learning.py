"""O'quv reja, mini dars va sertifikat. AI mock qilingan: haqiqiy API chaqirilmaydi."""

import json
import random
import re
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.demo import reset_demo
from accounts.models import Student
from ai import learning as ai_learning
from jobs.models import Vacancy
from learning import content, services
from learning.admin import LearningPlanAdmin, LessonProgressAdmin
from learning.models import LearningPlan, LessonProgress
from skills import services as skill_services
from skills.models import Skill

AI_PLAN = {
    "title": "Excel: A2 dan B1 ga",
    "weeks": [
        {"week": 1, "topic": "Shartli formulalar", "lessons": ["COUNTIF va SUMIF", "AVERAGEIF bilan o'rtacha"]},
        {"week": 2, "topic": "IF va manzillar", "lessons": [{"id": "x", "title": "IF bilan shartli natija"}, "Absolyut manzil"]},
        {"week": 3, "topic": "VLOOKUP va pivot", "lessons": ["VLOOKUP", "Pivot jadval", "Xulosa", "Ortiqcha dars"]},
    ],
}

AI_LESSON = {
    "explanation": "AVERAGEIF shartga mos kataklarning o'rtachasini hisoblaydi. " * 4,
    "questions": [
        {"text": f"{n}-savol: AVERAGEIF nima qiladi?", "options": ["O'rtacha", "Yig'indi", "Son", "Eng katta"], "correct": 0}
        for n in range(1, 6)
    ],
}

# Mini dars mashqi: 1–4 son, 5 tanlash (to'g'risi 1-indeks).
MINI_RIGHT = {"q1": "4", "q2": "3", "q3": "3 300", "q4": "3450", "q5": "1"}


def ai_reply(data):
    return mock.patch("ai.client._call_model", return_value=json.dumps(data, ensure_ascii=False))


class LearningBase(TestCase):
    def setUp(self):
        reset_demo()
        self.excel = Skill.objects.get(code="excel")
        self.dilnoza = Student.objects.get(external_id="demo-dilnoza")
        self.vacancy = Vacancy.objects.filter(title="HR yordamchisi").first()
        self.login()

    def login(self, external_id="demo-dilnoza", client=None):
        (client or self.client).post(reverse("accounts:student_login"), {"person": external_id})

    def create(self, json_format=False, **extra):
        data = {"skill": "excel", "to": "3", **extra}
        if json_format:
            data["format"] = "json"
        return self.client.post(reverse("learning:plan_new"), data)

    def template_plan(self):
        with override_settings(ANTHROPIC_API_KEY=""):
            self.create()
        return LearningPlan.objects.get(student=self.dilnoza)

    def mini(self, plan):
        return plan.progress.get(lesson=content.MINI_LESSON_ID)

    def other(self, plan):
        return plan.progress.exclude(lesson=content.MINI_LESSON_ID).order_by("pk").first()


class PlanTests(LearningBase):
    def test_new_page_shows_gap_and_post_button(self):
        url = reverse("learning:plan_new") + f"?skill=excel&to=3&vakansiya={self.vacancy.pk}"
        page = self.client.get(url)
        self.assertContains(page, "Excel: A2 → B1")
        self.assertContains(page, "HR yordamchisi")
        self.assertContains(page, 'method="post"')
        self.assertFalse(LearningPlan.objects.exists())  # GET reja tuzmaydi

    def test_target_from_vacancy_and_label(self):
        page = self.client.get(reverse("learning:plan_new") + f"?skill=excel&vakansiya={self.vacancy.pk}")
        self.assertContains(page, "A2 → B1")
        page = self.client.get(reverse("learning:plan_new") + "?skill=excel&to=B2")
        self.assertContains(page, "A2 → B2")

    @override_settings(ANTHROPIC_API_KEY="")
    def test_without_key_template_plan_is_labelled(self):
        response = self.create()
        plan = LearningPlan.objects.get(student=self.dilnoza)
        self.assertRedirects(response, reverse("learning:plan", args=[plan.pk]), fetch_redirect_response=False)
        self.assertEqual(plan.source, LearningPlan.SOURCE_TEMPLATE)
        self.assertEqual((plan.from_level, plan.to_level), (2, 3))
        self.assertEqual(len(plan.weeks), 3)
        self.assertEqual(plan.weeks[0]["lessons"][0]["id"], content.MINI_LESSON_ID)
        self.assertEqual(plan.progress.count(), len(plan.lesson_titles()))
        page = self.client.get(reverse("learning:plan", args=[plan.pk]))
        self.assertContains(page, "Tayyor shablon reja")
        self.assertContains(page, "AI ulanmagan: tayyor shablon reja berildi.")
        self.assertContains(page, "Tez kunda")
        self.assertContains(page, "Darsni boshlash")

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_ai_plan_saved_with_fixed_first_lesson(self):
        with ai_reply(AI_PLAN) as call:
            response = self.create(json_format=True, vakansiya=self.vacancy.pk)
        data = response.json()
        plan = LearningPlan.objects.get(student=self.dilnoza)
        self.assertEqual(data, {"ok": True, "url": reverse("learning:plan", args=[plan.pk]), "source": "ai", "message": ""})
        self.assertEqual(plan.source, LearningPlan.SOURCE_AI)
        self.assertEqual(plan.title, "Excel: A2 dan B1 ga")
        self.assertEqual(plan.vacancy, self.vacancy)
        week1 = plan.weeks[0]["lessons"]
        # AI ham «COUNTIF va SUMIF» yozgan: takrorlanmaydi, 1-dars tayyor mini dars.
        self.assertEqual([l["id"] for l in week1], [content.MINI_LESSON_ID, "1-2"])
        self.assertEqual(week1[1]["title"], "AVERAGEIF bilan o'rtacha")
        self.assertEqual(plan.weeks[1]["lessons"][0], {"id": "2-1", "title": "IF bilan shartli natija"})
        self.assertEqual(len(plan.weeks[2]["lessons"]), ai_learning.MAX_LESSONS_PER_WEEK)
        system, user = call.call_args[0]
        self.assertNotIn("Dilnoza", user)
        self.assertNotIn("Rahimova", user)
        self.assertIn("Kerakli daraja: B1", user)
        page = self.client.get(data["url"])
        self.assertContains(page, "AI reja")
        self.assertContains(page, "Darsni boshlash")
        self.assertNotContains(page, "Tez kunda")

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_wrong_topics_from_last_attempt_go_to_ai(self):
        attempt = skill_services.start_attempt(self.dilnoza, self.excel)
        now = timezone.now()
        attempt.items.update(shown_at=now, answered_at=now, score=0.0)
        skill_services.finalize(attempt)
        topics = services.wrong_topics(self.dilnoza, self.excel)
        self.assertEqual(len(topics), services.WRONG_TOPICS_LIMIT)
        with ai_reply(AI_PLAN) as call:
            self.create()
        user = call.call_args[0][1]
        self.assertIn("Testda xato qilingan savollar", user)
        # AI ga «<» va «>» almashtirilib boradi (ai/learning.py _clean).
        self.assertIn(ai_learning._clean(topics[0])[:40], user)

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_ai_failure_gives_template_not_fake_ai(self):
        with mock.patch("ai.client._call_model", return_value="bu json emas"):
            data = self.create(json_format=True).json()
        plan = LearningPlan.objects.get(student=self.dilnoza)
        self.assertTrue(data["ok"])
        self.assertEqual(data["message"], "AI hozir javob bermadi: tayyor shablon reja berildi.")
        self.assertEqual(plan.source, LearningPlan.SOURCE_TEMPLATE)

    def test_validate_plan(self):
        self.assertRaises(ValueError, ai_learning.validate_plan, {"weeks": AI_PLAN["weeks"][:2]})
        bad = json.loads(json.dumps(AI_PLAN))
        bad["weeks"][1]["lessons"] = []
        self.assertRaises(ValueError, ai_learning.validate_plan, bad)
        bad["weeks"][1]["lessons"] = ["ok dars", 5]
        self.assertRaises(ValueError, ai_learning.validate_plan, bad)
        self.assertRaises(ValueError, ai_learning.validate_plan, ["emas"])
        good = ai_learning.validate_plan({**AI_PLAN, "title": ""})
        self.assertIsNone(good["title"])
        self.assertEqual(len(good["weeks"]), 3)

    def test_enough_level_no_plan(self):
        page = self.client.get(reverse("learning:plan_new") + "?skill=english&to=3")
        self.assertContains(page, "Darajangiz yetarli")
        data = self.client.post(reverse("learning:plan_new"), {"skill": "english", "to": "3", "format": "json"}).json()
        self.assertFalse(data["ok"])
        self.assertFalse(LearningPlan.objects.exists())

    def test_unknown_skill_404_and_foreign_vacancy_ignored(self):
        self.assertEqual(self.client.get(reverse("learning:plan_new") + "?skill=yoq").status_code, 404)
        page = self.client.get(reverse("learning:plan_new") + "?skill=excel&to=3&vakansiya=999999")
        self.assertEqual(page.status_code, 200)
        self.assertIsNone(page.context["vacancy"])

    def test_other_student_cannot_open_plan_or_lesson(self):
        plan = self.template_plan()
        self.login("demo-madina")
        self.assertEqual(self.client.get(reverse("learning:plan", args=[plan.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("learning:lesson", args=[self.mini(plan).pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("learning:lesson", args=[self.mini(plan).pk]), MINI_RIGHT).status_code, 404)

    def test_anonymous_redirected_to_login(self):
        self.client.post(reverse("accounts:student_logout"))
        response = self.client.get(reverse("learning:plan_new") + "?skill=excel")
        self.assertRedirects(response, reverse("accounts:student_login"), fetch_redirect_response=False)

    def test_profile_and_result_links(self):
        self.template_plan()
        profile = self.client.get(reverse("accounts:student_profile"))
        self.assertContains(profile, "O'quv rejalarim")
        attempt = skill_services.start_attempt(self.dilnoza, self.excel)
        now = timezone.now()
        attempt.items.update(shown_at=now, answered_at=now, score=0.0)
        skill_services.finalize(attempt)
        result = self.client.get(reverse("skills:result", args=[attempt.pk]))
        self.assertContains(result, reverse("learning:plan_new") + "?skill=excel&amp;to=1")

    def test_admin_is_read_only(self):
        for admin_class in (LearningPlanAdmin, LessonProgressAdmin):
            admin = admin_class(LearningPlan if admin_class is LearningPlanAdmin else LessonProgress, None)
            self.assertFalse(admin.has_change_permission(None))
            self.assertFalse(admin.has_add_permission(None))
            self.assertFalse(admin.has_delete_permission(None))


class MiniLessonTests(LearningBase):
    def setUp(self):
        super().setUp()
        self.plan = self.template_plan()
        self.row = self.mini(self.plan)
        self.url = reverse("learning:lesson", args=[self.row.pk])

    def test_content_hand_checked(self):
        """Mashq javoblari jadvaldan kod bilan qayta hisoblanadi: matn va kalit bir-biriga mos."""
        rows = content.SALES_ROWS
        self.assertEqual(len(rows), 8)
        answers = [q.get("answer") for q in content.MINI_LESSON_EXERCISE]
        self.assertEqual(answers[0], sum(1 for r in rows if r[2] == "Buxoro"))
        self.assertEqual(answers[1], sum(1 for r in rows if r[4] > 1000))
        self.assertEqual(answers[2], sum(r[4] for r in rows if r[1] == "Aziz"))
        self.assertEqual(answers[3], sum(r[4] for r in rows if r[2] == "Kogon"))
        choice = content.MINI_LESSON_EXERCISE[4]
        self.assertEqual(choice["options"][choice["correct"]], '=SUMIF(C2:C9;"Printer";D2:D9)')

    def test_page_has_table_and_five_questions_without_key(self):
        page = self.client.get(self.url)
        html = page.content.decode()
        self.assertContains(page, "COUNTIF va SUMIF")
        self.assertContains(page, "Mashqni tekshirish")
        self.assertEqual(html.count('name="q'), 4 + 4)  # 4 ta son maydoni + 4 ta variant
        self.assertEqual(len(re.findall(r"<tr><td class=\"ln-col\">", html)), 8)
        for secret in ("3300", "3450", "correct", "answer"):
            self.assertNotIn(secret, html)

    def test_four_of_five_passes_and_issues_certificate(self):
        response = self.client.post(self.url, {**MINI_RIGHT, "q4": "1"})
        self.assertRedirects(response, self.url + "#natija", fetch_redirect_response=False)
        self.row.refresh_from_db()
        self.assertEqual(self.row.score, 80)
        self.assertIsNotNone(self.row.completed_at)
        self.assertRegex(self.row.certificate_id, r"^[0-9a-f]{32}$")
        page = self.client.get(self.url)
        self.assertContains(page, "Mashq o'tildi")
        self.assertContains(page, "5 tadan 4 ta to'g'ri")
        self.assertContains(page, "4-savol")
        self.assertContains(page, reverse("learning:certificate", args=[self.row.certificate_id]))

    def test_three_of_five_fails_without_certificate(self):
        self.client.post(self.url, {**MINI_RIGHT, "q4": "1", "q5": "0"})
        self.row.refresh_from_db()
        self.assertEqual(self.row.score, 60)
        self.assertIsNone(self.row.completed_at)
        self.assertEqual(self.row.certificate_id, "")
        page = self.client.get(self.url)
        self.assertContains(page, "Hali o'tilmadi")
        self.assertContains(page, 'value="1"')  # javob formada qoladi

    def test_best_score_kept_certificate_stable(self):
        self.client.post(self.url, MINI_RIGHT)
        self.row.refresh_from_db()
        first = (self.row.score, self.row.completed_at, self.row.certificate_id)
        self.client.post(self.url, {"q1": "0"})
        self.row.refresh_from_db()
        self.assertEqual((self.row.score, self.row.completed_at, self.row.certificate_id), first)
        self.assertEqual(first[0], 100)

    def test_bad_input_scores_zero(self):
        self.client.post(self.url, {"q1": "<script>", "q5": "9"})
        self.row.refresh_from_db()
        self.assertEqual(self.row.score, 0)


class CertificateTests(LearningBase):
    def setUp(self):
        super().setUp()
        self.plan = self.template_plan()
        row = self.mini(self.plan)
        self.client.post(reverse("learning:lesson", args=[row.pk]), MINI_RIGHT)
        row.refresh_from_db()
        self.row = row
        self.url = reverse("learning:certificate", args=[row.certificate_id])

    def test_url_shape(self):
        self.assertEqual(self.url, f"/t/sertifikat/{self.row.certificate_id}/")

    def test_owner_sees_certificate_and_retest_button(self):
        page = self.client.get(self.url)
        self.assertContains(page, "Dilnoza Rahimova")
        self.assertContains(page, "Excel: COUNTIF va SUMIF")
        self.assertContains(page, self.row.certificate_id)
        self.assertContains(page, timezone.localtime(self.row.completed_at).strftime("%d.%m.%Y"))
        self.assertContains(page, "darajani oshirmaydi")
        self.assertContains(page, "Bu daraja emas")
        self.assertContains(page, f'href="{reverse("skills:test", args=["excel"])}"')
        self.assertContains(page, "Qayta test")

    def test_public_view_without_retest_button(self):
        self.client.post(reverse("accounts:student_logout"))
        page = self.client.get(self.url)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Dilnoza Rahimova")
        self.assertNotContains(page, reverse("skills:test", args=["excel"]))

    def test_unknown_or_unfinished_id_404(self):
        self.assertEqual(self.client.get(reverse("learning:certificate", args=["0" * 32])).status_code, 404)
        LessonProgress.objects.filter(pk=self.row.pk).update(completed_at=None)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_contract_row_for_free_retest(self):
        """skills ilovasi shu qator bo'yicha bepul qayta test ochadi: (talaba, ko'nikma) + certificate_id."""
        rows = LessonProgress.objects.filter(plan__student=self.dilnoza, plan__skill=self.excel).exclude(certificate_id="")
        self.assertEqual(list(rows), [self.row])
        self.assertTrue(0 <= self.row.score <= 100)

    def test_plan_page_links_certificate(self):
        page = self.client.get(reverse("learning:plan", args=[self.plan.pk]))
        self.assertContains(page, "Modul sertifikati")
        self.assertContains(page, self.url)


class AILessonTests(LearningBase):
    def setUp(self):
        super().setUp()
        self.plan = self.template_plan()
        self.row = self.other(self.plan)
        self.url = reverse("learning:lesson", args=[self.row.pk])
        self.gen = reverse("learning:lesson_generate", args=[self.row.pk])

    @override_settings(ANTHROPIC_API_KEY="")
    def test_without_key_soon_and_honest_message(self):
        self.assertContains(self.client.get(self.url), "Tez kunda")
        data = self.client.post(self.gen).json()
        self.assertFalse(data["ok"])
        self.assertIn("AI ulanmagan", data["message"])
        self.row.refresh_from_db()
        self.assertEqual((self.row.explanation, self.row.questions), ("", []))

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_generated_once_and_stored(self):
        page = self.client.get(self.url)
        self.assertContains(page, "data-lesson-generate")
        with ai_reply(AI_LESSON) as call:
            self.assertEqual(self.client.post(self.gen).json(), {"ok": True})
            self.assertEqual(self.client.post(self.gen).json(), {"ok": True})
            page = self.client.get(self.url)
        self.assertEqual(call.call_count, 1)
        _, user = call.call_args[0]
        self.assertNotIn("Dilnoza", user)
        self.row.refresh_from_db()
        self.assertEqual(len(self.row.questions), 5)
        self.assertIsNotNone(self.row.generated_at)
        self.assertContains(page, "AI yozgan dars")
        self.assertContains(page, "AVERAGEIF shartga mos")
        self.assertNotIn("correct", page.content.decode())

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_ai_failure_no_fake_lesson(self):
        with mock.patch("ai.client._call_model", return_value="{}"):
            data = self.client.post(self.gen).json()
        self.assertFalse(data["ok"])
        self.assertIn("AI hozir javob bermadi", data["message"])
        self.row.refresh_from_db()
        self.assertIsNone(self.row.generated_at)

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_graded_on_server_no_certificate_for_ai_lesson(self):
        with ai_reply(AI_LESSON):
            self.client.post(self.gen)
        self.row.refresh_from_db()
        right = {f"q{n}": str(q["correct"]) for n, q in enumerate(self.row.questions, start=1)}
        self.client.post(self.url, right)
        self.row.refresh_from_db()
        self.assertEqual(self.row.score, 100)
        self.assertIsNotNone(self.row.completed_at)
        self.assertEqual(self.row.certificate_id, "")

    def test_validate_lesson_shuffles_but_keeps_answer(self):
        data = ai_learning.validate_lesson(json.loads(json.dumps(AI_LESSON)), rng=random.Random(3))
        for q in data["questions"]:
            self.assertEqual(q["options"][q["correct"]], "O'rtacha")
        bad = json.loads(json.dumps(AI_LESSON))
        bad["questions"] = bad["questions"][:4]
        self.assertRaises(ValueError, ai_learning.validate_lesson, bad)
        bad = json.loads(json.dumps(AI_LESSON))
        bad["questions"][0]["correct"] = 7
        self.assertRaises(ValueError, ai_learning.validate_lesson, bad)
        bad["questions"][0]["correct"] = True
        self.assertRaises(ValueError, ai_learning.validate_lesson, bad)
