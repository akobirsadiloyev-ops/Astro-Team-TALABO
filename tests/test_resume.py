from django.test import TestCase
from django.urls import reverse

from accounts.demo import reset_demo
from accounts.models import Student
from jobs.models import Vacancy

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
