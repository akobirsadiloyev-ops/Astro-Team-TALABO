from fractions import Fraction

from django.test import TestCase
from django.urls import reverse

from accounts.demo import reset_demo
from accounts.models import Employer, Student
from jobs.matching import rank_candidates, round_half_up
from jobs.models import Vacancy
from skills.models import Skill, SkillResult, TestAttempt

OFFICE_MANAGER = {
    "title": "Ofis menejeri",
    "region": "Buxoro viloyati",
    "city": "Buxoro",
    "salary": "5 000 000",
    "req_skill": ["excel", "english", "computer"],
    "req_level": ["3", "3", "3"],
}


def ranking(vacancy, **kwargs):
    return [(m.student.full_name, m.percent) for m in rank_candidates(vacancy, **kwargs)]


class MatchingTest(TestCase):
    def setUp(self):
        reset_demo()

    def create_office_manager(self):
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000001"})
        response = self.client.post(reverse("jobs:vacancy_new"), OFFICE_MANAGER)
        vacancy = Vacancy.objects.get(title="Ofis menejeri")
        self.assertRedirects(response, reverse("jobs:candidates", args=[vacancy.pk]))
        return vacancy

    def give_dilnoza_excel_b1(self, trust=90, proctored=True):
        SkillResult.objects.filter(student__external_id="demo-dilnoza", skill__code="excel").update(
            level=3, trust=trust, is_proctored=proctored
        )

    def test_office_manager_ranking_is_exact(self):
        vacancy = self.create_office_manager()
        expected = [("Madina Sobirova", 88), ("Dilnoza Rahimova", 72), ("Sardor To'rayev", 71), ("Javohir Karimov", 68)]
        self.assertEqual(ranking(vacancy), expected)
        self.assertEqual(vacancy.salary, 5_000_000)
        page = self.client.get(reverse("jobs:candidates", args=[vacancy.pk]))
        for _, percent in expected:
            self.assertContains(page, f"{percent}%")
        self.assertContains(page, "Nega mos?")

    def test_ranking_is_same_after_demo_reset(self):
        self.create_office_manager()
        self.give_dilnoza_excel_b1()
        reset_demo()
        self.assertFalse(Vacancy.objects.filter(title="Ofis menejeri").exists())
        vacancy = self.create_office_manager()
        self.assertEqual([p for _, p in ranking(vacancy)], [88, 72, 71, 68])

    def test_dilnoza_first_after_excel_b1(self):
        vacancy = self.create_office_manager()
        self.give_dilnoza_excel_b1()
        self.assertEqual(ranking(vacancy)[0], ("Dilnoza Rahimova", 95))

    def test_dilnoza_other_vacancies_before_and_after(self):
        titles = ["HR yordamchisi", "Savdo operatori", "Mijozlar bilan ishlash", "Ma'lumotlar operatori", "Buxgalter yordamchisi"]
        before = [61, 62, 93, 91, 20]
        after = [95, 96, 93, 95, 54]
        dilnoza = Student.objects.get(external_id="demo-dilnoza")

        def percents():
            result = []
            for title in titles:
                matches = {m.student: m.percent for m in rank_candidates(Vacancy.objects.get(title=title))}
                result.append(matches[dilnoza])
            return result

        self.assertEqual(percents(), before)
        self.give_dilnoza_excel_b1()
        self.assertEqual(percents(), after)

    def test_electric_without_company_questions(self):
        vacancy = Vacancy.objects.get(title="Elektrik montajchi")
        self.assertEqual(ranking(vacancy), [("Jasur Nazarov", 92), ("Bekzod Ismoilov", 85), ("Otabek Qodirov", 33)])

    def test_proctored_only_filter(self):
        vacancy = self.create_office_manager()
        self.assertEqual(ranking(vacancy, proctored_only=True), [("Sardor To'rayev", 71)])
        page = self.client.get(reverse("jobs:candidates", args=[vacancy.pk]) + "?otm=1")
        self.assertNotContains(page, "Madina Sobirova")

    def test_other_employer_cannot_open_ranking(self):
        vacancy = self.create_office_manager()
        self.client.post(reverse("accounts:employer_logout"))
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000002"})
        self.assertEqual(self.client.get(reverse("jobs:candidates", args=[vacancy.pk])).status_code, 404)

    def test_vacancy_without_requirements_is_rejected(self):
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000001"})
        response = self.client.post(reverse("jobs:vacancy_new"), {**OFFICE_MANAGER, "req_skill": ["", ""]})
        self.assertContains(response, "Kamida bitta")
        self.assertFalse(Vacancy.objects.filter(title="Ofis menejeri").exists())

    def test_half_rounds_up(self):
        self.assertEqual(round_half_up(Fraction(189, 2)), 95)
        self.assertEqual(round_half_up(Fraction(1899, 20)), 95)
        self.assertEqual(round_half_up(Fraction(1871, 20)), 94)


class DemoResetTest(TestCase):
    def test_real_users_are_untouched(self):
        reset_demo()
        excel = Skill.objects.get(code="excel")
        real = Student.objects.create(full_name="Sinovchi", region="Buxoro viloyati", is_demo=False)
        attempt = TestAttempt.objects.create(student=real, skill=excel, status=TestAttempt.STATUS_FINISHED, points=15, level=3, trust=20)
        SkillResult.objects.create(student=real, skill=excel, attempt=attempt, level=3, trust=20)
        reset_demo()
        self.assertTrue(SkillResult.objects.filter(student=real, level=3).exists())
        self.assertTrue(TestAttempt.objects.filter(pk=attempt.pk).exists())

    def test_real_students_not_in_demo_ranking(self):
        reset_demo()
        excel = Skill.objects.get(code="excel")
        real = Student.objects.create(full_name="Sinovchi", region="Buxoro viloyati", is_demo=False)
        SkillResult.objects.create(student=real, skill=excel, level=4, trust=70)
        names = [m.student.full_name for m in rank_candidates(Vacancy.objects.get(title="HR yordamchisi"))]
        self.assertNotIn("Sinovchi", names)

    def test_demo_reset_restores_changed_results(self):
        reset_demo()
        SkillResult.objects.filter(student__external_id="demo-dilnoza").delete()
        Employer.objects.create(name="Tasodifiy", stir="123456789", is_demo=True)
        reset_demo()
        self.assertEqual(SkillResult.objects.filter(student__external_id="demo-dilnoza").count(), 3)
        self.assertFalse(Employer.objects.filter(stir="123456789").exists())

    def test_home_button_resets_demo_and_logs_out(self):
        reset_demo()
        self.client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        SkillResult.objects.filter(student__external_id="demo-dilnoza").delete()
        self.client.post(reverse("accounts:demo_restart"))
        self.assertNotIn("student_id", self.client.session)
        self.assertEqual(SkillResult.objects.filter(student__external_id="demo-dilnoza").count(), 3)
