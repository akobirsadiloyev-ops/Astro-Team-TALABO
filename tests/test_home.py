"""Bosh sahifa: AI vitrina (namuna suhbat, jonli mikrofon), rol kartalaridagi AI belgilari va demo tugmasi."""

from unittest import mock

from django.test import TestCase
from django.urls import reverse

from accounts.demo import reset_demo
from skills.models import SkillResult


class HomeAiShowcaseTest(TestCase):
    def get_home(self):
        response = self.client.get(reverse("accounts:home"))
        self.assertEqual(response.status_code, 200)
        return response

    def test_home_renders_problem_and_roles(self):
        response = self.get_home()
        self.assertContains(response, "Diplom bor, lekin ish beruvchi rezyumega ishonmaydi")
        self.assertContains(response, "Rolingizni tanlang")
        for url in ["accounts:student_login", "accounts:employer_login", "accounts:proctor_login"]:
            self.assertContains(response, f'href="{reverse(url)}"')

    def test_interview_sample_is_labeled_namuna(self):
        response = self.get_home()
        self.assertContains(response, 'id="ai-sample"')
        self.assertContains(response, "Namuna")
        self.assertContains(response, "AI bahosi · namuna")
        self.assertContains(response, "COUNTIF")
        self.assertContains(response, "data-listen")
        self.assertContains(response, "data-replay")
        # «AI tahlil qilyapti…» umumiy komponentdan olinadi
        self.assertContains(response, 'id="ai-sample-think"')
        self.assertContains(response, "AI tahlil qilyapti…")

    def test_big_mic_targets_demo_textarea(self):
        response = self.get_home()
        self.assertContains(response, 'id="home-mic"')
        self.assertContains(response, "ai-mic ai-mic-lg")
        self.assertContains(response, 'data-target="#home-mic-text"')
        self.assertContains(response, '<textarea id="home-mic-text"')
        self.assertContains(response, "data-mic-fallback")
        self.assertContains(response, "AI ga ham yuborilmaydi va saqlanmaydi")

    def test_voice_line_and_placeholder_example_is_namuna(self):
        content = self.get_home().content.decode()
        self.assertIn("Ish beruvchi vakansiyani ovoz bilan aytadi, AI formani to'ldiradi", content)
        self.assertIn('placeholder="Namuna: ', content)

    def test_role_cards_have_ai_badges(self):
        content = self.get_home().content.decode()
        for badge in [
            "AI suhbat",
            "AI o'quv reja",
            "Ovozli AI vakansiya",
            "AI xulosa",
            "Natijaga odam tegolmaydi",
        ]:
            with self.subTest(badge=badge):
                self.assertIn(f'<span class="ai-badge">{badge}</span>', content)

    def test_home_makes_no_ai_call(self):
        with mock.patch("ai.client._call_model", side_effect=AssertionError("AI chaqirilmasligi kerak")):
            self.get_home()

    def test_footer_contact_and_demo_note_kept(self):
        with self.settings(CONTACT_EMAIL="info@example.uz", CONTACT_TELEGRAM="@talabo_demo"):
            response = self.get_home()
        self.assertContains(response, "mailto:info@example.uz")
        self.assertContains(response, "https://t.me/talabo_demo")
        self.assertContains(response, "Demo'dagi barcha odam va korxona o'ylab topilgan.")

    def test_demo_restart_button_still_works(self):
        response = self.get_home()
        self.assertContains(response, f'action="{reverse("accounts:demo_restart")}"')
        self.assertContains(response, "Qayta boshlash")
        reset_demo()
        self.client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        SkillResult.objects.filter(student__external_id="demo-dilnoza").delete()
        response = self.client.post(reverse("accounts:demo_restart"), follow=True)
        self.assertRedirects(response, reverse("accounts:home"))
        self.assertContains(response, "Demo qayta boshlandi")
        self.assertNotIn("student_id", self.client.session)
        self.assertEqual(SkillResult.objects.filter(student__external_id="demo-dilnoza").count(), 3)
