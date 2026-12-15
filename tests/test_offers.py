"""«Taklif» tugmasi: ish beruvchi yuboradi, talaba qabul qiladi yoki rad etadi."""

from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.test import Client, TestCase
from django.urls import reverse

from accounts.demo import reset_demo
from accounts.models import Employer, Student
from jobs.matching import rank_candidates
from jobs.models import Offer, Vacancy, VacancyRequirement
from proctoring.models import AuditLog
from skills.models import Skill, SkillResult

HR = "HR yordamchisi"            # 999000003, nomzodlar: madina, dilnoza, sardor, javohir
ELECTRIC = "Elektrik montajchi"  # 999000002, nomzodlar: jasur, bekzod, otabek


def employer_client(stir):
    client = Client()
    client.post(reverse("accounts:employer_login"), {"stir": stir})
    return client


def student_client(external_id):
    client = Client()
    client.post(reverse("accounts:student_login"), {"person": external_id})
    return client


class OfferTestBase(TestCase):
    def setUp(self):
        reset_demo()
        self.hr = Vacancy.objects.get(title=HR)
        self.electric = Vacancy.objects.get(title=ELECTRIC)
        self.madina = Student.objects.get(external_id="demo-madina")
        self.dilnoza = Student.objects.get(external_id="demo-dilnoza")
        self.jasur = Student.objects.get(external_id="demo-jasur")
        self.boss = employer_client("999000003")

    def send(self, client=None, vacancy=None, student=None, **data):
        url = reverse("jobs:offer_send", args=[(vacancy or self.hr).pk, (student or self.madina).pk])
        return (client or self.boss).post(url, data)

    def offer(self, message="Ertaga 10:00 da suhbatga keling."):
        self.send(message=message)
        return Offer.objects.get(vacancy=self.hr, student=self.madina)

    def respond(self, client, offer, action, **data):
        return client.post(reverse("tjobs:offer_respond", args=[offer.pk]), {"action": action, **data})


class EmployerSendTests(OfferTestBase):
    def test_form_post_creates_offer_and_audit(self):
        response = self.send(message="  Suhbatga keling.  ")
        self.assertRedirects(
            response, reverse("jobs:candidates", args=[self.hr.pk]) + f"#nomzod-{self.madina.pk}", fetch_redirect_response=False
        )
        offer = Offer.objects.get()
        self.assertEqual((offer.vacancy, offer.student, offer.status, offer.message), (self.hr, self.madina, Offer.STATUS_SENT, "Suhbatga keling."))
        self.assertIsNone(offer.responded_at)
        log = AuditLog.objects.get(action="taklif yuborildi")
        self.assertIn(f"ish beruvchi #{self.hr.employer_id}", log.actor)
        self.assertIn(f"taklif #{offer.pk}", log.object)

    def test_json_post_returns_status_html(self):
        response = self.send(format="json")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual((data["ok"], data["created"], data["status"], data["label"]), (True, True, "sent", "Taklif yuborildi"))
        self.assertIn("Taklif yuborildi", data["html"])
        self.assertNotIn("offers.js", data["html"])  # skript sahifada bor, qayta qo'shilmaydi

    def test_message_is_optional(self):
        self.send()
        self.assertEqual(Offer.objects.get().message, "")

    def test_message_over_500_is_rejected(self):
        response = self.send(message="a" * 501, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])
        self.assertFalse(Offer.objects.exists())
        self.send(message="a" * 500)
        self.assertEqual(len(Offer.objects.get().message), 500)

    def test_unique_per_vacancy_and_student(self):
        self.send(message="Birinchi")
        again = self.send(message="Ikkinchi", format="json").json()
        self.assertEqual((again["ok"], again["created"]), (True, False))
        self.assertEqual(Offer.objects.count(), 1)
        self.assertEqual(Offer.objects.get().message, "Birinchi")
        self.assertEqual(AuditLog.objects.filter(action="taklif yuborildi").count(), 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Offer.objects.create(vacancy=self.hr, student=self.madina)
        # Boshqa vakansiyaga shu talabaga alohida taklif bo'ladi.
        other = Vacancy.objects.get(title="Savdo operatori")
        self.send(vacancy=other)
        self.assertEqual(Offer.objects.filter(student=self.madina).count(), 2)

    def test_other_employers_vacancy_is_404(self):
        rustam = employer_client("999000001")
        self.assertEqual(self.send(client=rustam).status_code, 404)
        self.assertEqual(self.send(client=rustam, format="json").status_code, 404)
        self.assertFalse(Offer.objects.exists())

    def test_student_outside_ranking_is_404(self):
        self.assertNotIn(self.jasur, [m.student for m in rank_candidates(self.hr)])
        self.assertEqual(self.send(student=self.jasur).status_code, 404)
        self.assertEqual(self.boss.post(reverse("jobs:offer_send", args=[self.hr.pk, 99999])).status_code, 404)
        self.assertFalse(Offer.objects.exists())
        self.assertFalse(AuditLog.objects.filter(action="taklif yuborildi").exists())

    def test_real_student_never_reachable_from_demo_vacancy(self):
        real = Student.objects.create(full_name="Haqiqiy Talaba", external_id="real-1", region="Buxoro viloyati")
        for req in self.hr.requirements.all():
            SkillResult.objects.create(student=real, skill=req.skill, level=5, trust=100, is_proctored=True)
        self.assertNotIn(real, [m.student for m in rank_candidates(self.hr)])
        self.assertEqual(self.send(student=real).status_code, 404)

    def test_real_employer_cannot_reach_demo_student(self):
        real = Employer.objects.create(name="Haqiqiy MChJ", stir="301234567", region="Buxoro viloyati")
        vacancy = Vacancy.objects.create(employer=real, title="Operator", region="Buxoro viloyati")
        VacancyRequirement.objects.create(vacancy=vacancy, skill=Skill.objects.get(code="excel"), min_level=1)
        client = Client()
        session = client.session
        session["employer_id"] = real.pk
        session.save()
        self.assertEqual(rank_candidates(vacancy), [])
        self.assertEqual(self.send(client=client, vacancy=vacancy).status_code, 404)

    def test_login_and_post_required(self):
        url = reverse("jobs:offer_send", args=[self.hr.pk, self.madina.pk])
        self.assertRedirects(Client().post(url), reverse("accounts:employer_login"), fetch_redirect_response=False)
        self.assertEqual(self.boss.get(url).status_code, 405)
        # Talaba sessiyasi ish beruvchi o'rnini bosmaydi.
        self.assertRedirects(student_client("demo-madina").post(url), reverse("accounts:employer_login"), fetch_redirect_response=False)
        self.assertFalse(Offer.objects.exists())


class CandidatesPartialTests(OfferTestBase):
    def page(self):
        return self.boss.get(reverse("jobs:candidates", args=[self.hr.pk]))

    def test_every_candidate_gets_button(self):
        page = self.page()
        count = len(rank_candidates(self.hr))
        self.assertContains(page, "Taklif yuborish", count=count)
        self.assertContains(page, reverse("jobs:offer_send", args=[self.hr.pk, self.madina.pk]))
        self.assertContains(page, 'maxlength="500"', count=count)
        self.assertContains(page, "js/offers.js", count=1)
        self.assertContains(page, "data-offer-form", count=count)

    def test_card_shows_each_status(self):
        offer = self.offer("Suhbatga keling.")
        page = self.page()
        self.assertContains(page, "Taklif yuborildi", count=1)
        self.assertContains(page, "Suhbatga keling.")
        self.assertContains(page, "Taklif yuborish", count=len(rank_candidates(self.hr)) - 1)

        self.respond(student_client("demo-madina"), offer, "accept")
        self.assertContains(self.page(), "Qabul qildi")

        Offer.objects.filter(pk=offer.pk).update(status=Offer.STATUS_DECLINED)
        self.assertContains(self.page(), "Rad etdi")

    def test_offers_are_loaded_in_one_query(self):
        self.offer()
        self.send(student=self.dilnoza)
        vacancy = Vacancy.objects.get(pk=self.hr.pk)
        with self.assertNumQueries(1):
            html = "".join(
                render_to_string("jobs/_offer_button.html", {"vacancy": vacancy, "student": s})
                for s in (self.madina, self.dilnoza, self.jasur)
            )
        self.assertEqual(html.count("Taklif yuborildi"), 2)
        self.assertEqual(html.count("Taklif yuborish<"), 1)


class StudentRespondTests(OfferTestBase):
    def setUp(self):
        super().setUp()
        self.offer_obj = self.offer("Ertaga 10:00 da suhbatga keling.")
        self.madina_client = student_client("demo-madina")

    def test_offer_shown_on_profile_and_jobs(self):
        for url in (reverse("accounts:student_profile"), reverse("tjobs:student_jobs")):
            page = self.madina_client.get(url)
            self.assertContains(page, "Takliflar")
            self.assertContains(page, self.hr.employer.name)
            self.assertContains(page, HR)
            self.assertContains(page, "Ertaga 10:00 da suhbatga keling.")
            self.assertContains(page, "Qabul qilish")
            self.assertContains(page, "Rad etish")
            self.assertContains(page, "js/offers.js", count=1)

    def test_other_student_does_not_see_it(self):
        dilnoza = student_client("demo-dilnoza")
        for url in (reverse("accounts:student_profile"), reverse("tjobs:student_jobs")):
            page = dilnoza.get(url)
            self.assertNotContains(page, "Takliflar")
            self.assertNotContains(page, "Ertaga 10:00")

    def test_accept(self):
        response = self.respond(self.madina_client, self.offer_obj, "accept", next=reverse("accounts:student_profile"))
        self.assertRedirects(response, reverse("accounts:student_profile"), fetch_redirect_response=False)
        self.offer_obj.refresh_from_db()
        self.assertEqual(self.offer_obj.status, Offer.STATUS_ACCEPTED)
        self.assertIsNotNone(self.offer_obj.responded_at)
        log = AuditLog.objects.get(action="taklif qabul qilindi")
        self.assertEqual(log.actor, f"talaba #{self.madina.pk} {self.madina}")
        self.assertIn(f"taklif #{self.offer_obj.pk}", log.object)
        page = self.madina_client.get(reverse("accounts:student_profile"))
        self.assertContains(page, "Qabul qildingiz")
        self.assertNotContains(page, "Rad etish")

    def test_decline_json(self):
        response = self.respond(self.madina_client, self.offer_obj, "decline", format="json")
        data = response.json()
        self.assertEqual((data["ok"], data["status"], data["label"]), (True, "declined", "Rad etdingiz"))
        self.assertIn("Rad etdingiz", data["html"])
        self.assertNotIn("offers.js", data["html"])
        self.offer_obj.refresh_from_db()
        self.assertEqual(self.offer_obj.status, Offer.STATUS_DECLINED)
        self.assertTrue(AuditLog.objects.filter(action="taklif rad etildi", actor__startswith=f"talaba #{self.madina.pk}").exists())

    def test_answer_only_once(self):
        self.respond(self.madina_client, self.offer_obj, "accept")
        response = self.respond(self.madina_client, self.offer_obj, "decline", format="json")
        self.assertEqual(response.status_code, 409)
        self.assertFalse(response.json()["ok"])
        self.offer_obj.refresh_from_db()
        self.assertEqual(self.offer_obj.status, Offer.STATUS_ACCEPTED)
        self.assertEqual(AuditLog.objects.filter(action__startswith="taklif rad").count(), 0)
        self.assertEqual(AuditLog.objects.filter(action="taklif qabul qilindi").count(), 1)

    def test_bad_action(self):
        response = self.respond(self.madina_client, self.offer_obj, "maybe", format="json")
        self.assertEqual(response.status_code, 400)
        self.offer_obj.refresh_from_db()
        self.assertEqual(self.offer_obj.status, Offer.STATUS_SENT)

    def test_other_students_offer_is_404(self):
        dilnoza = student_client("demo-dilnoza")
        self.assertEqual(self.respond(dilnoza, self.offer_obj, "accept").status_code, 404)
        self.assertEqual(self.respond(dilnoza, self.offer_obj, "decline", format="json").status_code, 404)
        self.assertEqual(self.madina_client.post(reverse("tjobs:offer_respond", args=[99999]), {"action": "accept"}).status_code, 404)
        self.offer_obj.refresh_from_db()
        self.assertEqual(self.offer_obj.status, Offer.STATUS_SENT)
        self.assertFalse(AuditLog.objects.filter(action__in=["taklif qabul qilindi", "taklif rad etildi"]).exists())

    def test_employer_session_cannot_respond(self):
        response = self.respond(self.boss, self.offer_obj, "accept")
        self.assertRedirects(response, reverse("accounts:student_login"), fetch_redirect_response=False)
        self.offer_obj.refresh_from_db()
        self.assertEqual(self.offer_obj.status, Offer.STATUS_SENT)

    def test_unsafe_next_falls_back(self):
        response = self.respond(self.madina_client, self.offer_obj, "accept", next="https://evil.example/")
        self.assertRedirects(response, reverse("tjobs:student_jobs"), fetch_redirect_response=False)

    def test_demo_reset_removes_demo_offers(self):
        reset_demo()
        self.assertFalse(Offer.objects.exists())
