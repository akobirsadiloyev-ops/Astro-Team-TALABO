import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.demo import reset_demo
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
FAILED = "AI hozir ishlamayapti. Formani o'zingiz to'ldiring."


class VacancyAITest(TestCase):
    def setUp(self):
        reset_demo()
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000001"})

    def ask(self, text=RUSTAM_TEXT):
        response = self.client.post(reverse("jobs:vacancy_ai"), {"raw_text": text})
        self.assertEqual(response.status_code, 200)
        return response.json()

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_rustam_text_extracted(self):
        with patch("ai.client._call_model", return_value=RUSTAM_AI):
            data = self.ask()
        self.assertTrue(data["ok"])
        self.assertEqual(data["title"], "Ofis menejeri")
        self.assertEqual(data["region"], "Buxoro viloyati")
        self.assertEqual(data["salary"], 5000000)
        self.assertEqual(
            data["requirements"],
            [
                {"skill": "excel", "min_level": 3},
                {"skill": "english", "min_level": 3},
                {"skill": "computer", "min_level": 3},
            ],
        )

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_invalid_json_returns_fallback(self):
        with patch("ai.client._call_model", return_value="bu JSON emas"):
            data = self.ask()
        self.assertEqual(data, {"ok": False, "message": FAILED})

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_invalid_level_returns_fallback(self):
        bad = json.dumps({"title": "X", "requirements": [{"skill": "excel", "min_level": "C9"}]})
        with patch("ai.client._call_model", return_value=bad):
            self.assertFalse(self.ask()["ok"])

    @override_settings(ANTHROPIC_API_KEY="")
    def test_no_key_returns_fallback(self):
        self.assertEqual(self.ask(), {"ok": False, "message": FAILED})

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

    def test_form_page_renders(self):
        response = self.client.get(reverse("jobs:vacancy_new"))
        self.assertContains(response, 'id="ai-fill"')
        self.assertContains(response, 'name="raw_text"')
        self.assertContains(response, "Tungi smena")
