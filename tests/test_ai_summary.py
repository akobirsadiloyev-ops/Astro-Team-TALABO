"""Reytingdagi «AI xulosasi» va «Nega mos?» ichidagi AI suhbat xulosasi. AI mock qilingan."""

import json
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.demo import reset_demo
from accounts.models import Proctor
from jobs.matching import rank_candidates
from jobs.models import Vacancy
from skills.models import InterviewTurn, SkillResult, TestAttempt

OFF = "AI ulanmagan"
FAILED = "AI hozir javob bermadi"


def ai_reply(matches, **overrides):
    top = [
        {
            "candidate": f"Nomzod {i}",
            "strengths": f"Nomzod {i} talabdagi ko'nikmalarning ko'pini yopadi.",
            "risks": "Ishonch balli OTM nazoratisiz.",
            "ask": "Excelda hisobotni qanday tuzishini so'rang.",
        }
        for i in range(1, min(3, len(matches)) + 1)
    ]
    data = {
        "summary": f"Nomzod 1 {matches[0].percent}% bilan oldinda. Nomzod 2 va Nomzod 3 bir-biriga yaqin.",
        "top": top,
    }
    data.update(overrides)
    return json.dumps(data, ensure_ascii=False)


class AISummaryTest(TestCase):
    def setUp(self):
        reset_demo()
        cache.clear()
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000003"})
        self.vacancy = Vacancy.objects.get(title="Savdo operatori")
        self.url = reverse("jobs:candidates_ai_summary", args=[self.vacancy.pk])
        self.matches = rank_candidates(self.vacancy)

    def post(self, data=None):
        response = self.client.post(self.url, data or {})
        self.assertEqual(response.status_code, 200)
        return response.json()

    # --- Sahifa ---
    @override_settings(ANTHROPIC_API_KEY="")
    def test_page_without_key_is_honest(self):
        response = self.client.get(reverse("jobs:candidates", args=[self.vacancy.pk]))
        self.assertContains(response, "AI xulosasi")
        self.assertContains(response, "AI ulanmagan. Xulosa yo'q")
        self.assertContains(response, "AI reyting tartibi va foizlarni o'zgartirmaydi")
        self.assertNotContains(response, "ai-summary.js")
        self.assertNotContains(response, self.url)

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_page_with_key_loads_async(self):
        with patch("ai.client._call_model", side_effect=AssertionError("sahifa AI chaqirmasin")):
            response = self.client.get(reverse("jobs:candidates", args=[self.vacancy.pk]))
        self.assertContains(response, f'data-url="{self.url}"')
        self.assertContains(response, "AI tahlil qilyapti")
        self.assertContains(response, "ai-summary.js")
        self.assertContains(response, "Qayta urinish")

    # --- Endpoint: ruxsat ---
    def test_other_employers_vacancy_404(self):
        electric = Vacancy.objects.get(title="Elektrik montajchi")
        response = self.client.post(reverse("jobs:candidates_ai_summary", args=[electric.pk]))
        self.assertEqual(response.status_code, 404)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_requires_employer_login(self):
        self.client.post(reverse("accounts:employer_logout"))
        response = self.client.post(self.url)
        self.assertRedirects(response, reverse("accounts:employer_login"), fetch_redirect_response=False)

    # --- Kalitsiz va xato ---
    @override_settings(ANTHROPIC_API_KEY="")
    def test_no_key_returns_off_without_calling_ai(self):
        with patch("ai.client._call_model") as model:
            data = self.post()
        model.assert_not_called()
        self.assertFalse(data["ok"])
        self.assertEqual(data["state"], "off")
        self.assertIn(OFF, data["message"])
        self.assertNotIn("summary", data)

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_ai_failure_is_honest_and_not_cached(self):
        with patch("ai.client._call_model", side_effect=TimeoutError("15 s")):
            data = self.post()
        self.assertEqual((data["ok"], data["state"], data["retry"]), (False, "failed", True))
        self.assertIn(FAILED, data["message"])
        self.assertNotIn("summary", data)
        # Xato keshlanmaydi: qayta urinishda AI yana chaqiriladi.
        with patch("ai.client._call_model", return_value=ai_reply(self.matches)) as model:
            self.assertTrue(self.post()["ok"])
        model.assert_called_once()

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_invalid_json_fails(self):
        with patch("ai.client._call_model", return_value="bu JSON emas"):
            self.assertEqual(self.post()["state"], "failed")

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_invented_percent_rejected(self):
        reply = ai_reply(self.matches, summary="Nomzod 1 aslida 99% mos. Nomzod 2 ham kuchli.")
        with patch("ai.client._call_model", return_value=reply):
            self.assertEqual(self.post()["state"], "failed")

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_unknown_candidate_rejected(self):
        reply = ai_reply(self.matches, summary="Nomzod 9 eng yaxshisi. Qolganlari past.")
        with patch("ai.client._call_model", return_value=reply):
            self.assertEqual(self.post()["state"], "failed")

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_incomplete_top_rejected(self):
        reply = json.loads(ai_reply(self.matches))
        reply["top"] = reply["top"][:1]
        with patch("ai.client._call_model", return_value=json.dumps(reply)):
            self.assertEqual(self.post()["state"], "failed")

    # --- Anonimlik, ismga qaytarish, kesh ---
    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_prompt_is_anonymous_and_names_mapped_back(self):
        with patch("ai.client._call_model", return_value=ai_reply(self.matches)) as model:
            data = self.post()
        system, user = model.call_args.args
        prompt = system + user
        for m in self.matches:
            for part in m.student.full_name.split():
                self.assertNotIn(part, prompt)
            self.assertNotIn(m.student.external_id, prompt)
        self.assertNotIn("Buxoro", prompt)
        for proctor in Proctor.objects.all():
            self.assertNotIn(proctor.university, prompt)
        self.assertIn("Nomzod 1", user)
        self.assertIn(f'"foiz": {self.matches[0].percent}', user)

        self.assertTrue(data["ok"])
        names = [m.student.full_name for m in self.matches]
        self.assertTrue(data["summary"].startswith(f"{names[0]} {self.matches[0].percent}%"))
        self.assertNotIn("Nomzod", data["summary"])
        self.assertEqual([t["name"] for t in data["top"]], names[:3])
        # Foiz kodning o'zidan, AI dan emas; reyting o'zgarmagan.
        self.assertEqual([t["percent"] for t in data["top"]], [m.percent for m in self.matches[:3]])
        self.assertEqual([(m.student.pk, m.percent) for m in rank_candidates(self.vacancy)], [(m.student.pk, m.percent) for m in self.matches])

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_second_call_uses_cache(self):
        with patch("ai.client._call_model", return_value=ai_reply(self.matches)) as model:
            first = self.post()
            second = self.post()
        model.assert_called_once()
        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertEqual(first["summary"], second["summary"])

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_cache_key_changes_with_data(self):
        with patch("ai.client._call_model", return_value=ai_reply(self.matches)) as model:
            self.post()
            # Natija o'zgarsa (ishonch balli) kirish xeshi ham o'zgaradi: AI qayta so'raladi.
            result = SkillResult.objects.filter(student=self.matches[-1].student).first()
            result.trust = (result.trust + 7) % 100
            result.save()
            self.post()
        self.assertEqual(model.call_count, 2)


class InterviewDigestTest(TestCase):
    """«Nega mos?» ichida S va AI izohlari: bazadan, AI chaqiruvisiz."""

    def setUp(self):
        reset_demo()
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000003"})
        self.vacancy = Vacancy.objects.get(title="Savdo operatori")
        self.result = SkillResult.objects.select_related("student", "skill").get(
            student__external_id="demo-dilnoza", skill__code="excel"
        )

    def attach_attempt(self, interview_score):
        attempt = TestAttempt.objects.create(
            student=self.result.student,
            skill=self.result.skill,
            status=TestAttempt.STATUS_FINISHED,
            points=16,
            level=self.result.level,
            trust=self.result.trust,
            interview_score=interview_score,
        )
        self.result.attempt = attempt
        self.result.save()
        return attempt

    def page(self):
        with patch("ai.client._call_model", side_effect=AssertionError("AI chaqirilmasin")):
            return self.client.get(reverse("jobs:candidates", args=[self.vacancy.pk]))

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_s_and_comments_shown(self):
        attempt = self.attach_attempt(7)
        InterviewTurn.objects.create(attempt=attempt, order=1, question="Nega?", answer="MAXFIY JAVOB MATNI", score=4, comment="Usulni to'g'ri tushuntirdi.")
        InterviewTurn.objects.create(attempt=attempt, order=2, question="Shart o'zgarsa?", answer="ikkinchi javob", score=3, comment="Misol keltirmadi.")
        response = self.page()
        self.assertContains(response, "data-interview-digest", count=1)
        self.assertContains(response, "S = 7/10")
        self.assertContains(response, "1-savol: Usulni to&#x27;g&#x27;ri tushuntirdi.")
        self.assertContains(response, "4/5")
        self.assertContains(response, "2-savol: Misol keltirmadi.")
        self.assertNotContains(response, "MAXFIY JAVOB MATNI")

    def test_no_interview_shows_note(self):
        self.attach_attempt(None)
        response = self.page()
        self.assertNotContains(response, "data-interview-digest")
        self.assertContains(response, "AI suhbat o&#x27;tkazilmadi: AI ulanmagan")

    def test_unscored_interview_shows_note_and_turns(self):
        attempt = self.attach_attempt(None)
        InterviewTurn.objects.create(attempt=attempt, order=1, question="Nega?", answer="javob", score=None, comment="AI bu javobni baholay olmadi.")
        response = self.page()
        self.assertContains(response, "data-interview-digest", count=1)
        self.assertContains(response, "AI suhbat baholanmadi: AI javob bermadi")
        self.assertContains(response, "AI bu javobni baholay olmadi.")
