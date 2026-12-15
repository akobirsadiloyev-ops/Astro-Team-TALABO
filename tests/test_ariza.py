"""3-qism: ariza vaqti (server), ish sharoiti, AI bahosi va bajarilgan mezonlar (met), M' = 0,7M + 0,3K.

AI chaqiruvi faqat mock bilan: ai.client._call_model + ANTHROPIC_API_KEY="test-key".
"""

import json
import time
from fractions import Fraction
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.demo import reset_demo
from ai.answers import _validate
from jobs.forms import CONDITIONS, condition_label, known_conditions
from jobs.matching import rank_candidates
from jobs.models import Application, Vacancy, VacancyAnswer, VacancyQuestion
from jobs.student_views import ANSWER_SECONDS, NO_WINDOW, SUBMIT_GRACE_SECONDS

GOOD = "Avval umumiy yuklamani hisoblayman, sim kesimi va avtomat nominalini solishtiraman."


def by_id(vacancy):
    return {m.student.external_id: m for m in rank_candidates(vacancy)}


class ArizaBase(TestCase):
    def setUp(self):
        reset_demo()
        self.electric = Vacancy.objects.get(title="Elektrik montajchi")
        self.url = reverse("tjobs:apply", args=[self.electric.pk])
        self.key = f"ariza_start_{self.electric.pk}"

    def login(self, external_id="demo-otabek"):
        self.client.post(reverse("accounts:student_login"), {"person": external_id})

    def post_data(self, answer=GOOD, **conds):
        data = {f"cond_{c}": v for c, v in {"height": "1", "heavy": "1", **conds}.items()}
        for q in self.electric.questions.all():
            data[f"q_{q.pk}"] = answer
        return data

    def shift_start(self, seconds_ago):
        session = self.client.session
        session[self.key] = time.time() - seconds_ago
        session.save()

    def otabek_answer(self):
        return VacancyAnswer.objects.get(application__student__external_id="demo-otabek", application__vacancy=self.electric)


class ServerTimerTests(ArizaBase):
    def test_post_without_opening_page_is_rejected(self):
        self.login()
        response = self.client.post(self.url, self.post_data())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, NO_WINDOW)
        # Demo javobi joyida qoldi.
        self.assertEqual(self.otabek_answer().score, 2)

    def test_get_starts_timer_and_reload_does_not_extend_it(self):
        self.login()
        page = self.client.get(self.url)
        self.assertContains(page, f'data-remaining="{ANSWER_SECONDS}"')
        self.assertContains(page, f'data-limit="{ANSWER_SECONDS}"')
        self.shift_start(40)
        started = self.client.session[self.key]
        page = self.client.get(self.url)
        self.assertEqual(self.client.session[self.key], started)
        self.assertContains(page, f'data-remaining="{ANSWER_SECONDS - 40}"')

    def test_timer_restarts_after_window_expired(self):
        self.login()
        self.client.get(self.url)
        self.shift_start(ANSWER_SECONDS + 5)
        page = self.client.get(self.url)
        self.assertContains(page, f'data-remaining="{ANSWER_SECONDS}"')

    def test_time_limit_scales_with_question_count(self):
        VacancyQuestion.objects.create(vacancy=self.electric, text="Ikkinchi savol?", rubric="mezon", order=2)
        self.login()
        page = self.client.get(self.url)
        self.assertContains(page, f'data-limit="{2 * ANSWER_SECONDS}"')

    @override_settings(ANTHROPIC_API_KEY="")
    def test_post_after_deadline_and_grace_is_rejected(self):
        self.login()
        self.client.get(self.url)
        self.shift_start(ANSWER_SECONDS + SUBMIT_GRACE_SECONDS + 5)
        response = self.client.post(self.url, self.post_data())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Vaqt tugadi")
        self.assertEqual(self.otabek_answer().answer[:8], "Avtomatn")  # eski demo javob o'zgarmadi
        # Yangi vaqt boshlandi, eski matn qaytarilmadi.
        self.assertContains(response, f'data-remaining="{ANSWER_SECONDS}"')
        self.assertNotContains(response, GOOD)

    @override_settings(ANTHROPIC_API_KEY="")
    def test_post_inside_grace_is_accepted(self):
        self.login()
        self.client.get(self.url)
        self.shift_start(ANSWER_SECONDS + SUBMIT_GRACE_SECONDS - 5)
        response = self.client.post(self.url, self.post_data())
        self.assertRedirects(response, reverse("tjobs:student_jobs"))
        self.assertEqual(self.otabek_answer().answer, GOOD)
        self.assertNotIn(self.key, self.client.session)

    @override_settings(ANTHROPIC_API_KEY="")
    def test_validation_error_after_deadline_clears_text(self):
        self.login()
        self.client.get(self.url)
        self.shift_start(ANSWER_SECONDS + 5)
        short = "qisqa javob"
        response = self.client.post(self.url, self.post_data(answer=short))
        self.assertContains(response, "30–300 belgi")
        self.assertNotContains(response, short)  # vaqt qaytadan boshlandi: matn uzaytirilgan vaqtga o'tmaydi

    def test_vacancy_without_questions_has_no_timer(self):
        self.electric.questions.all().delete()
        self.login()
        page = self.client.get(self.url)
        self.assertNotContains(page, 'id="timer"')
        self.assertNotIn(self.key, self.client.session)
        response = self.client.post(self.url, {"cond_height": "1", "cond_heavy": "0"})
        self.assertRedirects(response, reverse("tjobs:student_jobs"))


class ConditionTests(ArizaBase):
    def test_conditions_are_one_list(self):
        self.assertEqual([c for c, _ in CONDITIONS], ["heavy", "height", "night", "outdoor"])
        self.assertEqual(known_conditions(["travel", "night", "heavy", "night"]), ["heavy", "night"])
        self.assertEqual(condition_label("height"), "Balandlikda ishlash")

    def test_apply_page_uses_same_labels(self):
        self.electric.conditions = ["height", "heavy", "travel"]
        self.electric.save()
        self.login()
        page = self.client.get(self.url)
        self.assertContains(page, "Balandlikda ishlash")
        self.assertContains(page, "Og&#x27;ir yuk ko&#x27;tarish")
        self.assertContains(page, "Tayyorman")
        self.assertContains(page, "Tayyor emasman")
        self.assertNotContains(page, "cond_travel")

    @override_settings(ANTHROPIC_API_KEY="")
    def test_missing_condition_choice_is_error(self):
        self.login()
        self.client.get(self.url)
        data = self.post_data()
        del data["cond_heavy"]
        response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "«Tayyorman» yoki «Tayyor emasman»ni tanlang")
        # Yozilgan javob yo'qolmaydi.
        self.assertContains(response, GOOD)

    @override_settings(ANTHROPIC_API_KEY="")
    def test_not_ready_saved_and_shown_to_employer(self):
        self.login()
        self.client.get(self.url)
        self.client.post(self.url, self.post_data(height="0"))
        app = Application.objects.get(student__external_id="demo-otabek", vacancy=self.electric)
        self.assertEqual(app.conditions, {"heavy": True, "height": False})
        otabek = by_id(self.electric)["demo-otabek"]
        self.assertEqual(otabek.condition_rows, [("Og'ir yuk ko'tarish", True), ("Balandlikda ishlash", False)])

        self.client.post(reverse("accounts:employer_login"), {"stir": "999000002"})
        page = self.client.get(reverse("jobs:candidates", args=[self.electric.pk]))
        self.assertContains(page, "O'zi bildirgan")
        self.assertContains(page, "Balandlikda ishlash: tayyor emas")

    def test_conditions_do_not_change_percent(self):
        Application.objects.filter(vacancy=self.electric).update(conditions={"height": False, "heavy": False})
        self.assertEqual([(m.student.external_id, m.percent) for m in rank_candidates(self.electric)],
                         [("demo-jasur", 92), ("demo-bekzod", 85), ("demo-otabek", 33)])

    def test_conditions_shown_for_vacancy_without_questions(self):
        self.electric.questions.all().delete()
        bekzod = by_id(self.electric)["demo-bekzod"]
        self.assertFalse(bekzod.has_questions)
        self.assertEqual(bekzod.condition_rows, [("Og'ir yuk ko'tarish", True), ("Balandlikda ishlash", True)])


class GradingTests(ArizaBase):
    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_met_and_comment_stored_and_shown(self):
        self.login()
        reply = json.dumps({"score": 4, "comment": "Yuklama va sim kesimi bor.", "met": ["umumiy yuklama", "sim kesimi"]})
        with mock.patch("ai.client._call_model", return_value=reply) as model:
            self.client.get(self.url)
            response = self.client.post(self.url, self.post_data())
        self.assertRedirects(response, reverse("tjobs:student_jobs"))
        answer = self.otabek_answer()
        self.assertEqual((answer.score, answer.comment, answer.met), (4, "Yuklama va sim kesimi bor.", ["umumiy yuklama", "sim kesimi"]))
        self.assertEqual(answer.application.question_score, 80)
        # AI'ga ism va shaxsiy ma'lumot bormaydi, mezon boradi.
        system, user = model.call_args.args
        for private in ("Otabek", "Qodirov", "demo-otabek", "Buxoro viloyati"):
            self.assertNotIn(private, user)
        self.assertIn("sim kesimi va avtomat nominalini solishtirish", user)

        self.client.post(reverse("accounts:employer_login"), {"stir": "999000002"})
        page = self.client.get(reverse("jobs:candidates", args=[self.electric.pk]))
        self.assertContains(page, "AI bahosi 4/5")
        self.assertContains(page, "Yuklama va sim kesimi bor.")
        self.assertContains(page, "sim kesimi")

    def test_demo_seed_has_met_criteria(self):
        jasur = VacancyAnswer.objects.get(application__student__external_id="demo-jasur")
        self.assertEqual(len(jasur.met), 3)
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000002"})
        page = self.client.get(reverse("jobs:candidates", args=[self.electric.pk]))
        self.assertContains(page, "avtomatni shunchaki kattasiga almashtirmaslik")
        self.assertContains(page, "AI bahosi 5/5")

    def test_validate_rules(self):
        self.assertEqual(_validate({"score": 2.5, "comment": " ok ", "met": ["a", "", " b "]}), {"score": 3, "comment": "ok", "met": ["a", "b"]})
        self.assertEqual(_validate({"score": 5})["met"], [])
        for bad in ({"score": True}, {"score": 6}, {"score": -1}, {"score": "5"}, {"score": 3, "met": "a"}, {}):
            with self.assertRaises(ValueError):
                _validate(bad)

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_out_of_range_score_is_not_stored(self):
        self.login()
        with mock.patch("ai.client._call_model", return_value=json.dumps({"score": 9, "comment": "a'lo", "met": []})):
            self.client.get(self.url)
            self.client.post(self.url, self.post_data())
        answer = self.otabek_answer()
        self.assertIsNone(answer.score)
        self.assertEqual((answer.comment, answer.met), ("", []))
        self.assertTrue(by_id(self.electric)["demo-otabek"].pending)

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_ai_error_stores_answer_without_score(self):
        self.login()
        with mock.patch("ai.client._call_model", side_effect=TimeoutError("vaqt")):
            self.client.get(self.url)
            response = self.client.post(self.url, self.post_data(), follow=True)
        self.assertContains(response, "AI hozir javob bermadi")
        answer = self.otabek_answer()
        self.assertEqual(answer.answer, GOOD)
        self.assertIsNone(answer.score)
        self.assertIsNone(answer.application.question_score)
        matches = rank_candidates(self.electric)
        self.assertEqual([(m.student.external_id, m.percent, m.pending) for m in matches],
                         [("demo-jasur", 92, False), ("demo-bekzod", 85, False), ("demo-otabek", 30, True)])

        self.client.post(reverse("accounts:employer_login"), {"stir": "999000002"})
        page = self.client.get(reverse("jobs:candidates", args=[self.electric.pk]))
        self.assertContains(page, "Javob kutilmoqda")
        self.assertContains(page, "AI hozir javob bermadi: baho yo'q")

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_partial_ai_failure_gives_no_k(self):
        VacancyQuestion.objects.create(vacancy=self.electric, text="Rozetkani qanday almashtirasiz?", rubric="tokni o'chirish", order=2)
        self.login()
        ok = json.dumps({"score": 5, "comment": "Yaxshi", "met": ["yuklama"]})
        with mock.patch("ai.client._call_model", side_effect=[ok, ValueError("x"), ValueError("x")]):
            self.client.get(self.url)
            self.client.post(self.url, self.post_data())
        app = Application.objects.get(student__external_id="demo-otabek", vacancy=self.electric)
        self.assertEqual(sorted((a.score is None) for a in app.answers.all()), [False, True])
        self.assertIsNone(app.question_score)
        otabek = by_id(self.electric)["demo-otabek"]
        self.assertTrue(otabek.pending)
        self.assertIsNone(otabek.k_raw)  # bitta bahodan K to'qilmaydi
        self.assertEqual(otabek.percent, 30)

    def test_apply_page_has_mic_paste_block_and_thinking(self):
        self.login()
        page = self.client.get(self.url)
        q = self.electric.questions.first()
        self.assertContains(page, f'id="q_{q.pk}-mic"')
        self.assertContains(page, 'onpaste="return false"')
        self.assertContains(page, 'id="apply-thinking"')
        self.assertContains(page, "AI tahlil qilyapti")
        self.assertContains(page, 'class="btn btn-primary w-full"')

    @override_settings(ANTHROPIC_API_KEY="")
    def test_no_ai_key_notice_on_apply_page(self):
        self.login()
        self.assertContains(self.client.get(self.url), "AI ulanmagan")


class QuestionFormTests(TestCase):
    def setUp(self):
        reset_demo()
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000003"})

    def post(self, texts, rubrics):
        return self.client.post(reverse("jobs:vacancy_new"), {
            "title": "Sinov ishi", "region": "Buxoro viloyati", "salary": "",
            "req_skill": ["excel"], "req_level": ["2"], "vq_text": texts, "vq_rubric": rubrics,
        })

    def test_rubric_without_text_is_error(self):
        response = self.post(["", ""], ["Mezon bor", ""])
        self.assertContains(response, "savolning o&#x27;zi yo&#x27;q")
        self.assertFalse(Vacancy.objects.filter(title="Sinov ishi").exists())

    def test_more_than_three_questions_rejected(self):
        response = self.post(["a?", "b?", "c?", "d?"], ["m", "m", "m", "m"])
        self.assertContains(response, "Ko&#x27;pi bilan 3 ta savol")
        self.assertFalse(Vacancy.objects.filter(title="Sinov ishi").exists())

    def test_three_questions_saved_in_order(self):
        self.post(["a?", "b?", "c?"], ["m1", "m2", "m3"])
        vacancy = Vacancy.objects.get(title="Sinov ishi")
        self.assertEqual([(q.order, q.text, q.rubric) for q in vacancy.questions.all()],
                         [(1, "a?", "m1"), (2, "b?", "m2"), (3, "c?", "m3")])

    def test_form_shows_privacy_note(self):
        self.assertContains(self.client.get(reverse("jobs:vacancy_new")), "jins, yosh, oila va sog'liq haqida savol berilmaydi")


class FormulaTests(TestCase):
    """M' = 0,7M + 0,3K qo'lda hisoblangan misollar bilan."""

    def setUp(self):
        reset_demo()
        self.electric = Vacancy.objects.get(title="Elektrik montajchi")

    def test_electric_exact_fractions(self):
        # Jasur:  M = 60·1/1 + 30·60/100 + 10 = 88;    K = 5/5·100 = 100; M' = 61,6 + 30 = 91,6 → 92
        # Bekzod: M = 60 + 30·85/100 + 10 = 95,5;      K = 60;            M' = 66,85 + 18 = 84,85 → 85
        # Otabek: M = 0 + 30·65/100 + 10 = 29,5;       K = 40;            M' = 20,65 + 12 = 32,65 → 33
        m = by_id(self.electric)
        expected = {
            "demo-jasur": (Fraction(88), Fraction(100), Fraction(916, 10), 92),
            "demo-bekzod": (Fraction(955, 10), Fraction(60), Fraction(8485, 100), 85),
            "demo-otabek": (Fraction(295, 10), Fraction(40), Fraction(3265, 100), 33),
        }
        for sid, (base, k, raw, percent) in expected.items():
            self.assertEqual((m[sid].base_raw, m[sid].k_raw, m[sid].raw, m[sid].percent), (base, k, raw, percent), sid)
        self.assertEqual([x.student.external_id for x in rank_candidates(self.electric)], ["demo-jasur", "demo-bekzod", "demo-otabek"])

    def test_two_questions_average(self):
        # Otabek ikki savolga 4 va 3: K = (4 + 3) / 2 · 20 = 70; M' = 0,7·29,5 + 0,3·70 = 20,65 + 21 = 41,65 → 42
        q2 = VacancyQuestion.objects.create(vacancy=self.electric, text="Ikkinchi savol?", rubric="mezon", order=2)
        app = Application.objects.get(student__external_id="demo-otabek", vacancy=self.electric)
        app.answers.update(score=4)
        VacancyAnswer.objects.create(application=app, question=q2, answer="javob", score=3)
        otabek = by_id(self.electric)["demo-otabek"]
        self.assertEqual(otabek.k_raw, Fraction(70))
        self.assertEqual(otabek.raw, Fraction(4165, 100))
        self.assertEqual(otabek.percent, 42)
        # Jasur va Bekzod 2-savolga javob bermagan: K yo'q, «Javob kutilmoqda», foiz M.
        jasur = by_id(self.electric)["demo-jasur"]
        self.assertTrue(jasur.pending)
        self.assertEqual(jasur.percent, 88)

    def test_without_questions_m_is_unchanged(self):
        self.electric.questions.all().delete()
        result = [(m.student.external_id, m.percent, m.pending) for m in rank_candidates(self.electric)]
        self.assertEqual(result, [("demo-bekzod", 96, False), ("demo-jasur", 88, False), ("demo-otabek", 30, False)])

    def test_office_manager_with_unanswered_question_keeps_m(self):
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000001"})
        self.client.post(reverse("jobs:vacancy_new"), {
            "title": "Ofis menejeri", "region": "Buxoro viloyati", "city": "Buxoro", "salary": "5 000 000",
            "req_skill": ["excel", "english", "computer"], "req_level": ["3", "3", "3"],
            "vq_text": ["Excelda VLOOKUP nima uchun kerak?"], "vq_rubric": ["ikki jadvalni kalit bo'yicha bog'lash"],
        })
        vacancy = Vacancy.objects.get(title="Ofis menejeri")
        matches = rank_candidates(vacancy)
        self.assertEqual([(m.student.full_name, m.percent) for m in matches],
                         [("Madina Sobirova", 88), ("Dilnoza Rahimova", 72), ("Sardor To'rayev", 71), ("Javohir Karimov", 68)])
        self.assertTrue(all(m.pending for m in matches))
