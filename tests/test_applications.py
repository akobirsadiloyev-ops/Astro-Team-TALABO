import json
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.demo import reset_demo
from jobs.matching import rank_candidates
from jobs.models import Application, Vacancy


def ranking(vacancy):
    return [(m.student.full_name, m.percent) for m in rank_candidates(vacancy)]


class QuestionFormulaTests(TestCase):
    def setUp(self):
        reset_demo()
        self.electric = Vacancy.objects.get(title="Elektrik montajchi")

    def test_electric_ranking_with_questions(self):
        self.assertEqual(ranking(self.electric), [("Jasur Nazarov", 92), ("Bekzod Ismoilov", 85), ("Otabek Qodirov", 33)])
        top = rank_candidates(self.electric)[0]
        self.assertEqual((top.base_percent, top.question_score, top.pending), (88, 100, False))

    def login(self, external_id="demo-otabek"):
        self.client.post(reverse("accounts:student_login"), {"person": external_id})

    def apply_post(self, answer="Avval umumiy yuklamani hisoblayman, sim kesimi va avtomat nominalini solishtiraman."):
        q = self.electric.questions.first()
        # Vaqtni server sahifa ochilganda boshlaydi.
        self.client.get(reverse("tjobs:apply", args=[self.electric.pk]))
        return self.client.post(
            reverse("tjobs:apply", args=[self.electric.pk]),
            {"cond_height": "1", "cond_heavy": "1", f"q_{q.pk}": answer},
        )

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_apply_with_ai_score(self):
        self.login()
        reply = json.dumps({"score": 5, "comment": "Yaxshi", "met": ["yuklama"]})
        with mock.patch("ai.client._call_model", return_value=reply):
            response = self.apply_post()
        self.assertRedirects(response, reverse("tjobs:student_jobs"))
        app = Application.objects.get(student__external_id="demo-otabek", vacancy=self.electric)
        self.assertEqual(app.question_score, 100)
        self.assertEqual(app.conditions, {"height": True, "heavy": True})
        otabek = [m for m in rank_candidates(self.electric) if m.student.external_id == "demo-otabek"][0]
        self.assertEqual(otabek.percent, 51)  # 0,7·30 + 0,3·100

    @override_settings(ANTHROPIC_API_KEY="")
    def test_apply_without_ai_is_pending(self):
        self.login()
        self.apply_post()
        app = Application.objects.get(student__external_id="demo-otabek", vacancy=self.electric)
        self.assertIsNone(app.question_score)
        self.assertIsNone(app.answers.get().score)
        matches = rank_candidates(self.electric)
        self.assertEqual(matches[-1].student.external_id, "demo-otabek")
        self.assertTrue(matches[-1].pending)
        self.assertEqual(matches[-1].percent, 30)

    def test_short_answer_rejected(self):
        self.login()
        response = self.apply_post(answer="qisqa")
        self.assertEqual(response.status_code, 200)

    def test_pages_open_for_student(self):
        self.login("demo-jasur")
        self.assertContains(self.client.get(reverse("tjobs:student_jobs")), "Elektrik montajchi")
        page = self.client.get(reverse("tjobs:apply", args=[self.electric.pk]))
        self.assertContains(page, "Ariza yuborish")
        self.assertContains(page, "Tayyorman")

    def test_anonymous_redirected(self):
        self.assertEqual(self.client.get(reverse("tjobs:student_jobs")).status_code, 302)
        self.assertEqual(self.client.get(reverse("tjobs:apply", args=[self.electric.pk])).status_code, 302)

    def test_candidates_page_shows_formula_and_pending(self):
        Application.objects.filter(student__external_id="demo-otabek").delete()
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000002"})
        page = self.client.get(reverse("jobs:candidates", args=[self.electric.pk]))
        self.assertContains(page, "0,7 × M + 0,3 × K")
        self.assertContains(page, "O'zi bildirgan")
        self.assertContains(page, "Javob kutilmoqda")
        self.assertContains(page, "92%")
