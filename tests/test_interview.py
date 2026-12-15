import json
from unittest import mock

from django.test import override_settings
from django.urls import reverse

from skills import scoring
from skills.models import InterviewTurn, SkillResult, TestAttempt

from .test_test_flow import TestFlowBase


def fake_model(scores):
    scores = list(scores)

    def call(system, user):
        if "suhbat o'tkazuvchisan" in system:
            return json.dumps({"question": "Nega shunday? Shart o'zgarsa-chi?"})
        value = scores.pop(0)
        return value if isinstance(value, str) else json.dumps({"score": value, "comment": "Yaxshi."})

    return call


ANSWER = "Chunki tok kuchi kuchlanishga to'g'ri proporsional, qarshilik ortsa tok kamayadi."


@override_settings(ANTHROPIC_API_KEY="test-key")
class InterviewTest(TestFlowBase):
    def run_with_interview(self, scores, correct=True):
        with mock.patch("ai.client._call_model", side_effect=fake_model(scores)):
            attempt = self.start(self.electric)
            url = reverse("skills:test", args=[self.electric.code])
            for _ in range(scoring.QUESTIONS_PER_TEST):
                page = self.client.get(url)
                item = page.context["item"]
                from .helpers import correct_post

                data = correct_post(item.question) if correct else {}
                last = self.client.post(url, {"action": "next", "order": item.order, **data})
            self.assertRedirects(last, reverse("skills:interview", args=[attempt.pk]), fetch_redirect_response=False)
            attempt.refresh_from_db()
            self.assertEqual(attempt.status, TestAttempt.STATUS_INTERVIEW)
            self.assertEqual(InterviewTurn.objects.filter(attempt=attempt).count(), 2)
            iurl = reverse("skills:interview", args=[attempt.pk])
            page = self.client.get(iurl)
            self.assertContains(page, "Javob berish")
            self.assertContains(page, "onpaste")
            for order in (1, 2):
                self.client.post(iurl, {"order": order, "answer": ANSWER})
            final = self.client.get(iurl)
            self.assertRedirects(final, reverse("skills:result", args=[attempt.pk]), fetch_redirect_response=False)
        attempt.refresh_from_db()
        return attempt

    def test_good_answers_keep_level(self):
        attempt = self.run_with_interview([4, 4])
        self.assertEqual(attempt.status, TestAttempt.STATUS_FINISHED)
        self.assertEqual(attempt.interview_score, 8)
        self.assertEqual(attempt.level, 4)
        self.assertEqual(attempt.trust, 5 * 8 + 20)
        self.assertEqual(SkillResult.objects.get(student=self.student, skill=self.electric).trust, 60)

    def test_low_score_drops_one_level(self):
        attempt = self.run_with_interview([1, 2])
        self.assertEqual(attempt.interview_score, 3)
        self.assertEqual(attempt.level, 3)

    def test_invalid_json_gives_no_fake_score(self):
        attempt = self.run_with_interview(["bu json emas"] * 4)
        self.assertEqual(attempt.status, TestAttempt.STATUS_FINISHED)
        self.assertIsNone(attempt.interview_score)
        self.assertEqual(attempt.level, 4)

    def test_out_of_range_score_rejected(self):
        attempt = self.run_with_interview([9, 9, 9, 9])
        self.assertIsNone(attempt.interview_score)

    def test_other_student_gets_404(self):
        with mock.patch("ai.client._call_model", side_effect=fake_model([])):
            attempt = self.run_test(self.electric)
        self.assertEqual(attempt.status, TestAttempt.STATUS_INTERVIEW)
        self.client.post(reverse("accounts:student_login"), {"person": "demo-madina"})
        page = self.client.get(reverse("skills:interview", args=[attempt.pk]))
        self.assertEqual(page.status_code, 404)


class NoKeyTest(TestFlowBase):
    @override_settings(ANTHROPIC_API_KEY="")
    def test_without_key_goes_to_result(self):
        attempt = self.run_test(self.electric)
        self.assertEqual(attempt.status, TestAttempt.STATUS_FINISHED)
        self.assertFalse(InterviewTurn.objects.filter(attempt=attempt).exists())
