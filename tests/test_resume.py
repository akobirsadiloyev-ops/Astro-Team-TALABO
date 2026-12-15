from django.test import TestCase
from django.urls import reverse

from accounts.demo import reset_demo
from accounts.models import Student
from jobs.models import Vacancy
from skills.models import Skill, SkillResult

from .test_matching import OFFICE_MANAGER


class ResumeTest(TestCase):
    def setUp(self):
        reset_demo()
        self.dilnoza = Student.objects.get(external_id="demo-dilnoza")

    def test_student_sees_own_resume_without_contacts(self):
        self.client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        response = self.client.get(reverse("accounts:student_resume"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.dilnoza.full_name)
        self.assertContains(response, "Tasdiqlangan ko'nikmalar")
        self.assertNotContains(response, "PIN")

    def test_employer_sees_only_ranked_candidate(self):
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000001"})
        self.client.post(reverse("jobs:vacancy_new"), OFFICE_MANAGER)
        vacancy = Vacancy.objects.get(title="Ofis menejeri")
        ok = self.client.get(reverse("accounts:candidate_resume", args=[vacancy.pk, self.dilnoza.pk]))
        self.assertEqual(ok.status_code, 200)
        self.assertContains(ok, self.dilnoza.full_name)
        missing = self.client.get(reverse("accounts:candidate_resume", args=[vacancy.pk, 999999]))
        self.assertEqual(missing.status_code, 404)

    def test_other_employers_vacancy_is_404(self):
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000001"})
        self.client.post(reverse("jobs:vacancy_new"), OFFICE_MANAGER)
        vacancy = Vacancy.objects.get(title="Ofis menejeri")
        self.client.post(reverse("accounts:employer_logout"))
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000003"})
        response = self.client.get(reverse("accounts:candidate_resume", args=[vacancy.pk, self.dilnoza.pk]))
        self.assertEqual(response.status_code, 404)

    def test_real_student_resume_is_honest(self):
        excel = Skill.objects.get(code="excel")
        self.client.post(reverse("accounts:student_try"), {"nickname": "Sinovchi", "consent": "on"})
        real = Student.objects.get(full_name="Sinovchi")
        SkillResult.objects.create(student=real, skill=excel, level=3, trust=20, is_proctored=False)
        SkillResult.objects.create(student=real, skill=Skill.objects.get(code="electric"), level=None, trust=10)
        response = self.client.get(reverse("accounts:student_resume"))
        self.assertContains(response, "<td class=\"py-2 pr-3 font-semibold\">Excel</td>", html=False)
        self.assertContains(response, "B1")
        self.assertContains(response, "20/100")
        self.assertContains(response, "Online")
        # Darajasi berilmagan natija rezyumeda yo'q, demo belgisi ham yo'q.
        self.assertNotContains(response, "10/100")
        self.assertNotContains(response, "Demo profil")
        self.assertContains(response, reverse("accounts:pricing"))

    def test_demo_resume_is_marked_and_prints_name(self):
        self.client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        response = self.client.get(reverse("accounts:student_resume"))
        self.assertContains(response, "Demo profil: odam va natijalar o'ylab topilgan.")
        self.assertContains(response, "window.print()")
        # Chop etishda faqat sayt sarlavhasi yashiriladi, rezyume ichidagi ism qoladi.
        self.assertContains(response, "body > header.site-header")
        self.assertNotContains(response, "header, footer, .no-print")


class ProfileJobsLinkTest(TestCase):
    def setUp(self):
        reset_demo()

    def test_profile_links_to_jobs(self):
        self.client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        page = self.client.get(reverse("accounts:student_profile"))
        self.assertContains(page, f'href="{reverse("tjobs:student_jobs")}"')
        self.assertContains(page, "Menga mos ishlar")
