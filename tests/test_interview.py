import json
from datetime import timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.demo import reset_demo
from jobs.models import Vacancy
from skills import scoring, services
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
        self.assertEqual(attempt.interview_note, "AI suhbat o'tkazilmadi: AI ulanmagan")


SECOND = "Agar kuchlanish ikki barobar oshsa, tok ham ikki barobar oshadi, qarshilik o'zgarmaydi."


@override_settings(ANTHROPIC_API_KEY="test-key")
class InterviewChatTest(TestFlowBase):
    """Chat: javob JSON orqali ketadi, baho, keyingi savol va yakun shu javobda keladi."""

    def to_interview(self):
        attempt = self.run_test(self.electric)
        self.assertEqual(attempt.status, TestAttempt.STATUS_INTERVIEW)
        return attempt

    def answer(self, attempt, order, text=ANSWER):
        return self.client.post(reverse("skills:interview_answer", args=[attempt.pk]), {"order": order, "answer": text})

    def test_chat_page_has_voice_timer_and_fallback_form(self):
        with mock.patch("ai.client._call_model", side_effect=fake_model([])):
            attempt = self.to_interview()
        page = self.client.get(reverse("skills:interview", args=[attempt.pk]))
        self.assertContains(page, "Nega shunday? Shart o&#x27;zgarsa-chi?")
        self.assertContains(page, "Qayta tinglash")
        self.assertContains(page, 'id="answer-mic"')
        self.assertContains(page, 'id="ai-thinking"')
        self.assertContains(page, "onpaste")
        self.assertContains(page, reverse("skills:interview_answer", args=[attempt.pk]))
        self.assertContains(page, f'action="{reverse("skills:interview", args=[attempt.pk])}"')
        self.assertContains(page, 'id="timer"')
        self.assertEqual(page.context["remaining"], 90)

    def test_full_chat_flow_two_questions_s_and_trust(self):
        model = mock.Mock(side_effect=fake_model([4, 3]))
        with mock.patch("ai.client._call_model", model):
            attempt = self.to_interview()
            first = self.answer(attempt, 1).json()
            self.assertTrue(first["ok"])
            self.assertEqual((first["turn"]["score"], first["turn"]["kind"]), (4, "ai"))
            self.assertIn("AI bahosi", first["score_html"])
            self.assertEqual(first["next"]["order"], 2)
            self.assertEqual(first["next"]["remaining"], 90)
            self.assertIn("Qayta tinglash", first["next_html"])
            self.assertIsNone(first["outcome"])
            # Sahifa qayta ochilsa 1-savol tarixi chatda turadi.
            page = self.client.get(reverse("skills:interview", args=[attempt.pk]))
            self.assertContains(page, "Yaxshi.")
            self.assertEqual(page.context["turn"]["order"], 2)

            second = self.answer(attempt, 2, SECOND).json()
        self.assertTrue(second["ok"])
        self.assertEqual(second["turn"]["score"], 3)
        self.assertIsNone(second["next"])
        outcome = second["outcome"]
        self.assertEqual((outcome["s"], outcome["s_max"], outcome["s_text"]), (7, 10, "4 + 3 = 7"))
        self.assertEqual(outcome["trust"], {"interview": 35, "tabs": 20, "proctored": 0, "total": 55})
        self.assertEqual(outcome["trust_text"], "I = 5S + max(0, 20 − 10T) + 30N = 35 + 20 + 0 = 55")
        self.assertEqual(outcome["rule"], "kept")
        self.assertIn("daraja o'zgarmadi (4-daraja)", outcome["rule_text"])
        self.assertIn("S = 7", second["outcome_html"])
        self.assertIn(reverse("skills:result", args=[attempt.pk]), second["outcome_html"])

        attempt.refresh_from_db()
        self.assertEqual(attempt.status, TestAttempt.STATUS_FINISHED)
        self.assertEqual((attempt.interview_score, attempt.level, attempt.trust), (7, 4, 55))
        self.assertEqual(SkillResult.objects.get(student=self.student, skill=self.electric).trust, 55)
        # AI'ga talabaning ismi ketmaydi.
        for call in model.call_args_list:
            self.assertNotIn("Dilnoza", call.args[1])
            self.assertNotIn("Rahimova", call.args[1])

        result = self.client.get(reverse("skills:result", args=[attempt.pk]))
        self.assertContains(result, 'id="ai-suhbat"')
        self.assertContains(result, "S = 7")
        self.assertContains(result, "AI suhbat: S = 7")
        self.assertNotContains(result, "keyingi bosqich")

    def test_low_total_drops_level_in_outcome(self):
        with mock.patch("ai.client._call_model", side_effect=fake_model([1, 2])):
            attempt = self.to_interview()
            self.answer(attempt, 1)
            outcome = self.answer(attempt, 2).json()["outcome"]
        self.assertEqual((outcome["s"], outcome["rule"]), (3, "dropped"))
        self.assertIn("4-daraja → 3-daraja", outcome["rule_text"])
        self.assertEqual(outcome["trust"]["interview"], 15)
        attempt.refresh_from_db()
        self.assertEqual((attempt.level, attempt.trust), (3, 35))

    def test_ai_failure_shows_no_fake_score(self):
        # 1-javob: AI ikki urinishda ham JSON bermadi. 2-javob: AI 5 qo'ydi.
        with mock.patch("ai.client._call_model", side_effect=fake_model(["json emas", "json emas", 5])):
            attempt = self.to_interview()
            first = self.answer(attempt, 1).json()
            self.assertTrue(first["ok"])
            self.assertIsNone(first["turn"]["score"])
            self.assertEqual(first["turn"]["kind"], "unscored")
            self.assertIn("AI bu javobni baholay olmadi", first["score_html"])
            self.assertNotIn("/5", first["score_html"])
            self.assertEqual(first["next"]["order"], 2)
            second = self.answer(attempt, 2, SECOND).json()
        self.assertEqual(second["turn"]["score"], 5)
        outcome = second["outcome"]
        self.assertIsNone(outcome["s"])
        self.assertEqual(outcome["rule"], "unscored")
        self.assertEqual(outcome["trust"]["interview"], 0)
        self.assertIn("S = —", second["outcome_html"])
        attempt.refresh_from_db()
        self.assertIsNone(attempt.interview_score)
        self.assertEqual((attempt.level, attempt.trust), (4, 20))
        self.assertEqual(attempt.interview_note, "AI suhbat baholanmadi: AI javob bermadi")
        result = self.client.get(reverse("skills:result", args=[attempt.pk]))
        self.assertContains(result, "AI bu javobni baholay olmadi")
        self.assertContains(result, "baholanmadi, S = 0")
        profile = self.client.get(reverse("accounts:student_profile"))
        self.assertContains(profile, "AI suhbat baholanmadi: AI javob bermadi")

    def test_timeout_gives_zero_without_asking_ai(self):
        model = mock.Mock(side_effect=fake_model([4]))
        with mock.patch("ai.client._call_model", model):
            attempt = self.to_interview()
            calls = model.call_count
            late = timezone.now() - timedelta(seconds=90 + scoring.TIME_GRACE_SECONDS + 2)
            InterviewTurn.objects.filter(attempt=attempt, order=1).update(created_at=late)
            page = self.client.get(reverse("skills:interview", args=[attempt.pk]))
            self.assertEqual(page.context["remaining"], 0)
            first = self.answer(attempt, 1).json()
            self.assertEqual(model.call_count, calls)
            self.assertEqual((first["turn"]["score"], first["turn"]["kind"]), (0, "rule"))
            self.assertEqual(first["turn"]["comment"], services.TIMEOUT_COMMENT)
            self.assertIn("Tizim", first["score_html"])
            # 2-savolning vaqti 1-savol yopilgandan keyin boshlanadi.
            self.assertEqual(first["next"]["remaining"], 90)
            second = self.answer(attempt, 2).json()
        self.assertEqual(second["outcome"]["s"], 4)
        self.assertEqual(second["outcome"]["rule"], "kept")

    def test_short_answer_gives_zero_without_asking_ai(self):
        model = mock.Mock(side_effect=fake_model([]))
        with mock.patch("ai.client._call_model", model):
            attempt = self.to_interview()
            calls = model.call_count
            first = self.answer(attempt, 1, "Bilmayman.").json()
        self.assertEqual(model.call_count, calls)
        self.assertEqual((first["turn"]["score"], first["turn"]["comment"]), (0, services.SHORT_COMMENT))

    def test_browser_timeout_flag_only_explains_zero(self):
        """Taymer tugab brauzer o'zi yuborsa: bo'sh javob «Vaqt tugadi», yozilgan javob esa odatdagidek baholanadi."""
        with mock.patch("ai.client._call_model", side_effect=fake_model([3])):
            attempt = self.to_interview()
            url = reverse("skills:interview_answer", args=[attempt.pk])
            first = self.client.post(url, {"order": 1, "answer": "", "timeout": "1"}).json()
            second = self.client.post(url, {"order": 2, "answer": SECOND, "timeout": "1"}).json()
        self.assertEqual((first["turn"]["score"], first["turn"]["comment"]), (0, services.TIMEOUT_COMMENT))
        self.assertEqual((second["turn"]["score"], second["turn"]["kind"]), (3, "ai"))
        self.assertEqual(second["outcome"]["s"], 3)

    def test_empty_ai_comment_still_closes_question(self):
        def call(system, user):
            if "suhbat o'tkazuvchisan" in system:
                return json.dumps({"question": "Nega shunday?"})
            return json.dumps({"score": 3, "comment": ""})

        with mock.patch("ai.client._call_model", side_effect=call):
            attempt = self.to_interview()
            first = self.answer(attempt, 1).json()
        self.assertEqual((first["turn"]["score"], first["turn"]["comment"]), (3, services.NO_COMMENT))
        self.assertEqual(first["next"]["order"], 2)

    def test_stale_or_repeated_order_is_ignored(self):
        with mock.patch("ai.client._call_model", side_effect=fake_model([4, 2])):
            attempt = self.to_interview()
            wrong = self.answer(attempt, 2)
            self.assertEqual(wrong.status_code, 409)
            self.assertEqual(wrong.json()["error"], "stale")
            self.assertFalse(InterviewTurn.objects.filter(attempt=attempt).exclude(comment="").exists())
            self.answer(attempt, 1)
            again = self.answer(attempt, 1, "Boshqa javob: buni ikkinchi marta yuboryapman, bu hisobga olinmasin.")
        self.assertEqual(again.status_code, 409)
        turn = InterviewTurn.objects.get(attempt=attempt, order=1)
        self.assertEqual((turn.answer, turn.score), (ANSWER, 4))
        self.assertEqual(InterviewTurn.objects.get(attempt=attempt, order=2).comment, "")

    def test_parallel_answer_is_written_once(self):
        with mock.patch("ai.client._call_model", side_effect=fake_model([4, 1])):
            attempt = self.to_interview()
            stale = InterviewTurn.objects.get(attempt=attempt, order=1)
            copy = InterviewTurn.objects.get(attempt=attempt, order=1)
            services.answer_turn(stale, ANSWER)
            result = services.answer_turn(copy, SECOND)
        self.assertEqual((result.answer, result.score), (ANSWER, 4))

    def test_finished_interview_and_other_student(self):
        with mock.patch("ai.client._call_model", side_effect=fake_model([4, 4])):
            attempt = self.to_interview()
            self.answer(attempt, 1)
            self.answer(attempt, 2)
            late = self.answer(attempt, 2)
        self.assertEqual(late.status_code, 409)
        self.assertEqual(late.json()["result_url"], reverse("skills:result", args=[attempt.pk]))
        self.assertEqual(self.client.get(reverse("skills:interview_answer", args=[attempt.pk])).status_code, 405)
        self.client.post(reverse("accounts:student_login"), {"person": "demo-madina"})
        self.assertEqual(self.answer(attempt, 1).status_code, 404)

    def test_fallback_form_post_after_json_answer(self):
        """JS ishlamasa (yoki tarmoq uzilsa) oddiy forma POST xuddi shu qoidalar bilan ishlaydi."""
        with mock.patch("ai.client._call_model", side_effect=fake_model([5, 4])):
            attempt = self.to_interview()
            iurl = reverse("skills:interview", args=[attempt.pk])
            self.answer(attempt, 1)
            # Eski sahifadan qayta yuborilgan 1-javob hisobga olinmaydi.
            self.client.post(iurl, {"order": 1, "answer": SECOND})
            self.assertEqual(InterviewTurn.objects.get(attempt=attempt, order=2).comment, "")
            response = self.client.post(iurl, {"order": 2, "answer": SECOND})
            self.assertRedirects(response, iurl, fetch_redirect_response=False)
            final = self.client.get(iurl)
        self.assertRedirects(final, reverse("skills:result", args=[attempt.pk]), fetch_redirect_response=False)
        attempt.refresh_from_db()
        self.assertEqual((attempt.interview_score, attempt.level, attempt.trust), (9, 4, 65))


class InterviewNoteTest(TestCase):
    """«Keyingi bosqich» o'rniga ochiq holat: AI ulanmagan yoki AI javob bermagan."""

    def setUp(self):
        reset_demo()
        self.vacancy = Vacancy.objects.get(title="Elektrik montajchi")
        self.result = SkillResult.objects.get(student__external_id="demo-jasur", skill__code="electric")
        self.attempt = TestAttempt.objects.create(
            student=self.result.student, skill=self.result.skill, status=TestAttempt.STATUS_FINISHED,
            points=25, level=self.result.level, trust=self.result.trust,
        )
        self.result.attempt = self.attempt
        self.result.save()
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000002"})

    def test_candidates_page_says_ai_not_connected(self):
        page = self.client.get(reverse("jobs:candidates", args=[self.vacancy.pk]))
        self.assertContains(page, "AI suhbat o&#x27;tkazilmadi: AI ulanmagan")
        self.assertNotContains(page, "keyingi bosqich")

    def test_candidates_page_says_ai_did_not_answer(self):
        InterviewTurn.objects.create(attempt=self.attempt, order=1, question="Nega?", comment=services.UNSCORED_COMMENT)
        page = self.client.get(reverse("jobs:candidates", args=[self.vacancy.pk]))
        self.assertContains(page, "AI suhbat baholanmadi: AI javob bermadi")

    def test_profile_says_ai_not_connected(self):
        self.client.post(reverse("accounts:student_login"), {"person": "demo-jasur"})
        page = self.client.get(reverse("accounts:student_profile"))
        self.assertContains(page, "AI suhbat o&#x27;tkazilmadi: AI ulanmagan")
        self.assertNotContains(page, "keyingi bosqich")

    def test_scored_attempt_has_no_note(self):
        self.attempt.interview_score = 8
        self.attempt.save()
        self.assertEqual(self.attempt.interview_note, "")
