from datetime import timedelta

from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.demo import reset_demo
from accounts.models import Proctor, Student
from jobs.matching import rank_candidates
from proctoring import services
from proctoring.models import AuditLog, ProctorSession
from skills import scoring
from skills.models import SkillResult, TestAttempt

from .helpers import correct_post, load_excel_bank
from .test_matching import OFFICE_MANAGER

PROCTOR_IP = "203.0.113.10"


def caddy(ip):
    """Caddy ortidagi so'rov: gunicorn'ga 127.0.0.1 dan keladi, haqiqiy IP X-Forwarded-For da."""
    return {"REMOTE_ADDR": "127.0.0.1", "HTTP_X_FORWARDED_FOR": ip}


@override_settings(TRUSTED_PROXIES=["127.0.0.1", "::1"])
class ProctorSessionTest(TestCase):
    def setUp(self):
        reset_demo()
        load_excel_bank()
        self.proctor_client = Client(**caddy(PROCTOR_IP))
        self.proctor_client.post(reverse("accounts:proctor_login"), {"person": "demo-proctor-bdu"})
        self.proctor_client.post(reverse("proctoring:session"), {"action": "open", "room": "214-xona"})
        self.session = ProctorSession.objects.get(closed_at__isnull=True)
        self.student_client = Client(**caddy(PROCTOR_IP))
        self.student_client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        self.dilnoza = Student.objects.get(external_id="demo-dilnoza")

    def start_excel(self, code, client=None):
        client = client or self.student_client
        # Dilnozada demo Excel natijasi bor, demak bu qayta test: «Pullik (demo)» tasdiqlangan. tests/test_retest.py
        return client.post(reverse("skills:test", args=["excel"]), {"action": "start", "session_code": code, "demo_paid": "1"})

    def attempt(self):
        return TestAttempt.objects.filter(student=self.dilnoza).first()

    def test_session_uses_real_ip_behind_caddy(self):
        self.assertEqual(self.session.ip, PROCTOR_IP)
        self.assertTrue(AuditLog.objects.filter(action="seans ochildi").exists())

    def test_xff_ignored_from_untrusted_source(self):
        request = RequestFactory().get("/", REMOTE_ADDR="198.51.100.7", HTTP_X_FORWARDED_FOR=PROCTOR_IP)
        self.assertEqual(services.client_ip(request), "198.51.100.7")

    def test_correct_code_binds_attempt(self):
        self.start_excel(services.current_code(self.session))
        self.assertEqual(self.attempt().session, self.session)
        self.assertTrue(AuditLog.objects.filter(action="test boshlandi", object__contains=f"OTM seansi #{self.session.pk}").exists())

    def test_previous_code_still_valid_for_60_seconds(self):
        self.session.opened_at -= timedelta(seconds=90)
        self.session.save()
        previous = services.code_for(self.session, services.step(self.session) - 1)
        self.start_excel(previous)
        self.assertEqual(self.attempt().session, self.session)

    def test_expired_code_is_rejected(self):
        self.session.opened_at -= timedelta(seconds=150)
        self.session.save()
        old = services.code_for(self.session, services.step(self.session) - 2)
        self.assertNotIn(old, {services.current_code(self.session), services.code_for(self.session, services.step(self.session) - 1)})
        self.start_excel(old)
        self.assertIsNone(self.attempt())

    def test_wrong_code_is_rejected(self):
        current = services.current_code(self.session)
        wrong = f"{(int(current) + 1) % 1_000_000:06d}"
        response = self.start_excel(wrong)
        self.assertIsNone(self.attempt())
        self.assertContains(self.student_client.get(response.url), "noto&#x27;g&#x27;ri yoki eskirgan")
        self.assertTrue(AuditLog.objects.filter(action="seans kodi rad etildi").exists())

    def test_other_network_is_rejected(self):
        home = Client(**caddy("198.51.100.99"))
        home.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        response = self.start_excel(services.current_code(self.session), client=home)
        self.assertIsNone(self.attempt())
        self.assertContains(home.get(response.url), "boshqa tarmoqdan")

    def test_closed_and_old_sessions_are_rejected(self):
        code = services.current_code(self.session)
        self.proctor_client.post(reverse("proctoring:session"), {"action": "close"})
        self.start_excel(code)
        self.assertIsNone(self.attempt())
        self.assertTrue(AuditLog.objects.filter(action="seans yopildi").exists())

        session = services.open_session(Proctor.objects.get(), "215-xona", PROCTOR_IP)
        session.opened_at -= timedelta(minutes=services.SESSION_MINUTES, seconds=1)
        session.save()
        self.start_excel(services.current_code(session))
        self.assertIsNone(self.attempt())
        self.assertIsNone(services.open_session_for(Proctor.objects.get()))

    def test_demo_reset_closes_demo_sessions(self):
        reset_demo()
        self.session.refresh_from_db()
        self.assertIsNotNone(self.session.closed_at)

    def test_code_rotates_every_60_seconds(self):
        now = timezone.now()
        codes = {services.current_code(self.session, now + timedelta(seconds=60 * i)) for i in range(5)}
        self.assertEqual(len(codes), 5)
        self.assertTrue(all(len(c) == 6 and c.isdigit() for c in codes))

    def test_dilnoza_excel_b1_proctored_is_first(self):
        """Excel B1, OTM nazoratida, S = 0, tab 0: ishonch 50, moslik 91%, reytingda birinchi."""
        self.start_excel(services.current_code(self.session))
        url = reverse("skills:test", args=["excel"])
        for _ in range(scoring.QUESTIONS_PER_TEST):
            item = self.student_client.get(url).context["item"]
            data = correct_post(item.question) if item.question.level < 4 else {}
            self.student_client.post(url, {"action": "next", "order": item.order, **data})
        attempt = self.attempt()
        self.assertEqual((attempt.status, attempt.points, attempt.level), ("finished", 17, 3))
        self.assertEqual((attempt.interview_score, attempt.tab_exits, attempt.trust), (None, 0, 50))
        result = SkillResult.objects.get(student=self.dilnoza, skill__code="excel")
        self.assertTrue(result.is_proctored)
        self.assertContains(self.student_client.get(reverse("accounts:student_profile")), "OTM nazoratida")

        employer = Client()
        employer.post(reverse("accounts:employer_login"), {"stir": "999000001"})
        employer.post(reverse("jobs:vacancy_new"), OFFICE_MANAGER)
        from jobs.models import Vacancy

        ranking = rank_candidates(Vacancy.objects.get(title="Ofis menejeri"))
        self.assertEqual((ranking[0].student.full_name, ranking[0].percent), ("Dilnoza Rahimova", 91))
        self.assertTrue(ranking[0].rows[0].proctored)

    def test_proctor_screen_hides_questions_answers_and_scores(self):
        self.start_excel(services.current_code(self.session))
        url = reverse("skills:test", args=["excel"])
        item = self.student_client.get(url).context["item"]
        self.student_client.post(url, {"action": "next", "order": item.order, **correct_post(item.question)})
        live = self.proctor_client.get(reverse("proctoring:session_live"))
        html = live.content.decode()
        self.assertIn("Dilnoza Rahimova", html)
        self.assertIn("2/10-savol", html)
        self.assertIn("Tab: 0/3", html)
        self.assertNotIn(item.question.text, html)
        for hidden in ("ball", "Ball", "daraja", "B1", "A2", "=COUNTIF"):
            self.assertNotIn(hidden, html)
        page = self.proctor_client.get(reverse("proctoring:session"))
        self.assertContains(page, services.current_code(self.session))
