import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.demo import reset_demo
from jobs.matching import rank_candidates
from jobs.models import Vacancy, VacancyQuestion

from .test_matching import OFFICE_MANAGER

RUSTAM_TEXT = (
    "Buxoroga ofis menejeri kerak. Excel va kompyuterni yaxshi bilsin, ingliz tili kamida B1. Maosh 5 million."
)
RUSTAM_AI = json.dumps(
    {
        "title": "Ofis menejeri",
        "region": "Buxoro",
        "is_remote": False,
        "salary": 5000000,
        "requirements": [
            {"skill": "excel", "min_level": "B1"},
            {"skill": "english", "min_level": "B1"},
            {"skill": "computer", "min_level": "B1"},
            {"skill": "nonexistent", "min_level": "B2"},
        ],
        "missing": ["shahar"],
    }
)
FAILED = "AI hozir javob bermadi. Formani o'zingiz to'ldiring."
OFF = "AI ulanmagan: formani o'zingiz to'ldiring."


def ai_reply(**fields):
    base = {
        "title": "Ofis menejeri",
        "region": "Buxoro viloyati",
        "is_remote": False,
        "salary": 5000000,
        "requirements": [{"skill": "excel", "min_level": "B1"}],
        "missing": [],
    }
    base.update(fields)
    return json.dumps(base)


class VacancyAITest(TestCase):
    def setUp(self):
        reset_demo()
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000001"})

    def ask(self, text=RUSTAM_TEXT):
        response = self.client.post(reverse("jobs:vacancy_ai"), {"raw_text": text})
        self.assertEqual(response.status_code, 200)
        return response.json()

    def ask_with(self, reply, text=RUSTAM_TEXT):
        with override_settings(ANTHROPIC_API_KEY="test-key"), patch("ai.client._call_model", return_value=reply) as model:
            return self.ask(text), model

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_rustam_text_extracted(self):
        with patch("ai.client._call_model", return_value=RUSTAM_AI) as model:
            data = self.ask()
        self.assertTrue(data["ok"])
        self.assertEqual(data["title"], "Ofis menejeri")
        self.assertEqual(data["region"], "Buxoro viloyati")
        self.assertEqual(data["salary"], 5000000)
        self.assertFalse(data["is_remote"])
        self.assertEqual(
            data["requirements"],
            [
                {"skill": "excel", "min_level": "B1", "level": 3},
                {"skill": "english", "min_level": "B1", "level": 3},
                {"skill": "computer", "min_level": "B1", "level": 3},
            ],
        )
        # Noma'lum ko'nikma tashlab yuboriladi va ochiq aytiladi.
        self.assertIn("nonexistent: tizimda bunday ko'nikma yo'q", data["missing"])
        # Prompt: so'zdan darajaga moslik, to'qimaslik va jins/yosh qoidasi. Matn foydalanuvchi qismida.
        system, user = model.call_args.args
        self.assertIn("«biladi» = A2, «yaxshi biladi» = B1, «mukammal» = B2", system)
        self.assertIn("missing", system)
        self.assertIn("Jins, yosh", system)
        self.assertIn("excel: Excel, A1–B2", system)
        self.assertIn("electric: Elektrik, 1–4-daraja", system)
        self.assertEqual(user, RUSTAM_TEXT)

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_rustam_result_fills_form_and_ranking(self):
        """AI javobi forma maydonlariga tushadi va joylangan vakansiya demo reytingini beradi."""
        with patch("ai.client._call_model", return_value=RUSTAM_AI):
            data = self.ask()
        post = {
            "title": data["title"],
            "region": data["region"],
            "city": data["city"] or "",
            "salary": str(data["salary"]),
            "req_skill": [r["skill"] for r in data["requirements"]],
            "req_level": [str(r["level"]) for r in data["requirements"]],
            "raw_text": RUSTAM_TEXT,
        }
        response = self.client.post(reverse("jobs:vacancy_new"), post)
        vacancy = Vacancy.objects.get(title="Ofis menejeri")
        self.assertRedirects(response, reverse("jobs:candidates", args=[vacancy.pk]))
        self.assertEqual(vacancy.salary, 5_000_000)
        self.assertEqual(vacancy.region, "Buxoro viloyati")
        self.assertEqual(vacancy.raw_text, RUSTAM_TEXT)
        self.assertEqual(
            sorted((r.skill.code, r.min_level) for r in vacancy.requirements.select_related("skill")),
            [("computer", 3), ("english", 3), ("excel", 3)],
        )
        self.assertEqual([m.percent for m in rank_candidates(vacancy)], [88, 72, 71, 68])

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_invalid_json_returns_fallback(self):
        with patch("ai.client._call_model", return_value="bu JSON emas"):
            data = self.ask()
        self.assertEqual(data, {"ok": False, "reason": "failed", "message": FAILED})

    def test_not_an_object_returns_fallback(self):
        data, _ = self.ask_with("[1, 2, 3]")
        self.assertFalse(data["ok"])
        self.assertEqual(data["message"], FAILED)

    def test_out_of_range_level_dropped_and_listed(self):
        reply = ai_reply(
            requirements=[
                {"skill": "excel", "min_level": "C9"},
                {"skill": "english", "min_level": "C1"},
                {"skill": "computer", "min_level": "yaxshi"},
                {"skill": "electric", "min_level": 2},
            ]
        )
        data, _ = self.ask_with(reply)
        self.assertTrue(data["ok"])
        self.assertEqual(data["requirements"], [{"skill": "electric", "min_level": "2-daraja", "level": 2}])
        self.assertIn("Excel: «C9» darajasi yo'q", data["missing"])
        self.assertIn("Ingliz tili: «C1» darajasi yo'q", data["missing"])
        self.assertIn("Kompyuter: «yaxshi» darajasi yo'q", data["missing"])

    def test_skill_by_name_and_duplicates(self):
        reply = ai_reply(
            requirements=[
                {"skill": "Excel", "min_level": "A2"},
                {"skill": "excel", "min_level": "B2"},
                {"skill": ["excel"], "min_level": "B1"},
                "excel",
            ]
        )
        data, _ = self.ask_with(reply)
        self.assertEqual(data["requirements"], [{"skill": "excel", "min_level": "A2", "level": 2}])

    def test_city_only_if_said(self):
        text = "Kogonda sotuvchi kerak, Excel biladi. Maosh 4 million."
        data, _ = self.ask_with(ai_reply(city="Kogon"), text)
        self.assertEqual(data["city"], "Kogon")
        data, _ = self.ask_with(ai_reply(city="G'ijduvon"), text)
        self.assertIsNone(data["city"])
        data, _ = self.ask_with(ai_reply(city="Buxoro viloyati"), text)
        self.assertIsNone(data["city"])

    def test_city_matches_without_apostrophe(self):
        data, _ = self.ask_with(ai_reply(city="G‘ijduvon"), "Gijduvonga elektrik kerak, maosh 6 mln")
        self.assertEqual(data["city"], "G‘ijduvon")

    def test_salary_not_in_text_is_dropped(self):
        data, _ = self.ask_with(ai_reply(salary=3000000), "Buxoroga ofis menejeri kerak, Excel yaxshi bilsin.")
        self.assertIsNone(data["salary"])
        self.assertIn("maosh", data["missing"])

    def test_bad_salary_values_dropped(self):
        for value in (True, -5, 5, "besh million", 10**12, 1.5):
            data, _ = self.ask_with(ai_reply(salary=value))
            self.assertIsNone(data["salary"], value)
        data, _ = self.ask_with(ai_reply(salary="5 000 000"))
        self.assertEqual(data["salary"], 5000000)

    def test_region_strict(self):
        cases = [
            ("Buxoro", "Buxoro viloyati"),
            ("buxoroga", "Buxoro viloyati"),
            ("Toshkent shahri", "Toshkent shahri"),
            ("Toshkent viloyati", "Toshkent viloyati"),
            ("Qoraqalpog‘iston", "Qoraqalpog'iston Respublikasi"),
            ("Toshkent", None),
            ("Bu", None),
            ("Moskva", None),
            (7, None),
        ]
        for value, expected in cases:
            data, _ = self.ask_with(ai_reply(region=value))
            self.assertEqual(data["region"], expected, value)
        data, _ = self.ask_with(ai_reply(region=None))
        self.assertIn("viloyat", data["missing"])
        data, _ = self.ask_with(ai_reply(region=None, is_remote=True))
        self.assertNotIn("viloyat", data["missing"])
        self.assertTrue(data["is_remote"])

    def test_is_remote_only_true_boolean(self):
        data, _ = self.ask_with(ai_reply(is_remote="true"))
        self.assertFalse(data["is_remote"])

    def test_gender_and_age_dropped_from_title(self):
        data, _ = self.ask_with(ai_reply(title="Kotiba (ayol, 25 yoshgacha)", missing=["erkak bo'lsin", "ish vaqti", "salary"]))
        self.assertEqual(data["title"], "Kotiba")
        self.assertEqual(data["missing"], ["ish vaqti"])

    def test_empty_ai_result_lists_missing_honestly(self):
        data, _ = self.ask_with("{}")
        self.assertTrue(data["ok"])
        self.assertEqual((data["title"], data["region"], data["salary"], data["requirements"]), (None, None, None, []))
        self.assertEqual(data["missing"], ["lavozim", "viloyat", "maosh", "ko'nikmalar"])

    @override_settings(ANTHROPIC_API_KEY="")
    def test_no_key_returns_honest_state(self):
        with patch("ai.client._call_model") as model:
            self.assertEqual(self.ask(), {"ok": False, "reason": "off", "message": OFF})
        model.assert_not_called()

    def test_empty_text_does_not_call_ai(self):
        data, model = self.ask_with(RUSTAM_AI, text="   ")
        self.assertEqual(data["reason"], "empty")
        model.assert_not_called()

    def test_ai_exception_returns_fallback(self):
        with override_settings(ANTHROPIC_API_KEY="test-key"), patch("ai.client._call_model", side_effect=TimeoutError):
            self.assertEqual(self.ask()["message"], FAILED)

    def test_anonymous_cannot_call(self):
        self.client.post(reverse("accounts:employer_logout"))
        with override_settings(ANTHROPIC_API_KEY="test-key"), patch("ai.client._call_model") as model:
            response = self.client.post(reverse("jobs:vacancy_ai"), {"raw_text": RUSTAM_TEXT})
        self.assertEqual(response.status_code, 302)
        model.assert_not_called()

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(reverse("jobs:vacancy_ai")).status_code, 405)

    def test_question_without_rubric_not_saved(self):
        post = {**OFFICE_MANAGER, "vq_text": ["Excelda VLOOKUP nima?", ""], "vq_rubric": ["", ""]}
        questions_before = VacancyQuestion.objects.count()
        response = self.client.post(reverse("jobs:vacancy_new"), post)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "mezonini yozing")
        self.assertFalse(Vacancy.objects.filter(title="Ofis menejeri").exists())
        self.assertEqual(VacancyQuestion.objects.count(), questions_before)

    def test_question_with_rubric_and_conditions_saved(self):
        post = {
            **OFFICE_MANAGER,
            "raw_text": RUSTAM_TEXT,
            "vq_text": ["Excelda VLOOKUP nima?", "", ""],
            "vq_rubric": ["Ikki jadvalni kalit bo'yicha bog'lashni tushuntiradi", "", ""],
            "conditions": ["night", "outdoor", "bogus"],
        }
        response = self.client.post(reverse("jobs:vacancy_new"), post)
        vacancy = Vacancy.objects.get(title="Ofis menejeri")
        self.assertRedirects(response, reverse("jobs:candidates", args=[vacancy.pk]))
        self.assertEqual(vacancy.conditions, ["night", "outdoor"])
        self.assertEqual(vacancy.raw_text, RUSTAM_TEXT)
        question = VacancyQuestion.objects.get(vacancy=vacancy)
        self.assertEqual(question.text, "Excelda VLOOKUP nima?")
        self.assertEqual(question.order, 1)

    def test_office_manager_post_still_works(self):
        response = self.client.post(reverse("jobs:vacancy_new"), OFFICE_MANAGER)
        vacancy = Vacancy.objects.get(title="Ofis menejeri")
        self.assertRedirects(response, reverse("jobs:candidates", args=[vacancy.pk]))
        self.assertEqual(vacancy.requirements.count(), 3)
        self.assertEqual(vacancy.conditions, [])

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_form_page_renders(self):
        response = self.client.get(reverse("jobs:vacancy_new"))
        self.assertContains(response, 'id="ai-fill"')
        self.assertContains(response, 'name="raw_text"')
        self.assertContains(response, "Tungi smena")
        self.assertContains(response, 'id="vac-mic"')
        self.assertContains(response, "ai-mic-lg")
        self.assertContains(response, 'data-target="#id_raw_text"')
        self.assertContains(response, 'data-ai="1"')
        self.assertContains(response, 'id="ai-thinking"')
        self.assertNotContains(response, "AI ulanmagan")

    @override_settings(ANTHROPIC_API_KEY="")
    def test_form_page_without_key_is_honest(self):
        response = self.client.get(reverse("jobs:vacancy_new"))
        self.assertContains(response, 'id="vac-mic"')  # ovoz brauzerda ishlaydi, kalit shart emas
        self.assertContains(response, 'data-ai="0"')
        self.assertContains(response, OFF)
        self.assertRegex(response.content.decode(), r'id="ai-fill"[^>]*disabled')
