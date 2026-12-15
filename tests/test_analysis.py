"""Moslik tahlili (/t/ishlar/<id>/) va «Yo'l ko'rsatuvchi» kartasi."""

import json
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.demo import reset_demo
from accounts.models import Employer, Student
from jobs.analysis import guide
from jobs.matching import rank_candidates
from jobs.models import Vacancy, VacancyRequirement
from skills.models import Skill, SkillResult

OFFICE_MANAGER = {
    "title": "Ofis menejeri",
    "region": "Buxoro viloyati",
    "city": "Buxoro",
    "salary": "5 000 000",
    "req_skill": ["excel", "english", "computer"],
    "req_level": ["3", "3", "3"],
}

AI_TEXT = "Avval Excel'dagi COUNTIF va SUMIF ni mashq qiling."


def ai_reply(system, user):
    return json.dumps({"text": AI_TEXT, "steps": ["COUNTIF mashqi", "SUMIF mashqi"]})


class AnalysisPageTest(TestCase):
    def setUp(self):
        reset_demo()
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000001"})
        self.client.post(reverse("jobs:vacancy_new"), OFFICE_MANAGER)
        self.vacancy = Vacancy.objects.get(title="Ofis menejeri")
        self.client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        self.dilnoza = Student.objects.get(external_id="demo-dilnoza")
        self.url = reverse("tjobs:analysis", args=[self.vacancy.pk])

    def test_requirements_side_by_side_red_and_check(self):
        page = self.client.get(self.url)
        self.assertEqual(page.status_code, 200)
        rows = {r.row.skill.code: r for r in page.context["a"].rows}
        self.assertFalse(rows["excel"].row.ok)
        self.assertTrue(rows["english"].row.ok)
        self.assertTrue(rows["computer"].row.ok)
        self.assertContains(page, 'data-req="excel" data-ok="0"')
        self.assertContains(page, 'data-req="english" data-ok="1"')
        self.assertContains(page, 'data-req="computer" data-ok="1"')
        self.assertContains(page, "border-l-coral")
        self.assertContains(page, "✕")
        self.assertContains(page, "✓")
        # Excel: kerak B1, menda A2.
        self.assertEqual((rows["excel"].row.required_label, rows["excel"].row.level_label), ("B1", "A2"))

    def test_percent_comes_from_matching(self):
        expected = {m.student: m.percent for m in rank_candidates(self.vacancy)}[self.dilnoza]
        self.assertEqual(expected, 72)
        page = self.client.get(self.url)
        self.assertEqual(page.context["m"].percent, expected)
        self.assertContains(page, "data-match-percent>72%")
        self.assertContains(page, "M = 60 × 2/3")
        # Excel B1 bo'lsa: 60 + 30 × 220/300 + 10 = 92 (kod hisoblaydi).
        self.assertEqual(page.context["a"].first.row.skill.code, "excel")
        self.assertEqual(page.context["a"].first.if_met, 92)
        self.assertContains(page, "72% → 92%")

    def test_plan_button_and_no_ai(self):
        page = self.client.get(self.url)
        self.assertContains(page, "AI o&#x27;quv rejasini tuzish")
        self.assertContains(page, f'href="/t/reja/yangi/?skill=excel&amp;to=3&amp;vakansiya={self.vacancy.pk}"')
        self.assertContains(page, "AI izohi: AI ulanmagan")
        self.assertNotContains(page, "keyingi bosqich")

    def test_trust_components_shown(self):
        # Urinish bilan yozilgan natija: tarkib ko'rinadi. Demo natijada tarkib yo'q deb ochiq aytiladi.
        page = self.client.get(self.url)
        self.assertContains(page, "Demo natija: ball tarkibi saqlanmagan.")
        self.assertContains(page, "65/100")

    def test_all_met_has_no_plan_button(self):
        self.client.post(reverse("accounts:student_login"), {"person": "demo-madina"})
        page = self.client.get(self.url)
        self.assertContains(page, "Barcha talablar bajarilgan")
        self.assertNotContains(page, "/t/reja/yangi/")
        self.assertNotContains(page, "AI izohi")

    def test_jobs_list_links_to_analysis(self):
        page = self.client.get(reverse("tjobs:student_jobs"))
        self.assertContains(page, reverse("tjobs:analysis", args=[self.vacancy.pk]))
        self.assertContains(page, "Tahlil")

    def test_hidden_vacancy_is_404(self):
        employer = Employer.objects.create(name="Haqiqiy MChJ", stir="123456789", is_demo=False)
        real = Vacancy.objects.create(employer=employer, title="Haqiqiy ish")
        self.assertEqual(self.client.get(reverse("tjobs:analysis", args=[real.pk])).status_code, 404)

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_ai_explanation_without_personal_data(self):
        page = self.client.get(self.url)
        self.assertContains(page, "data-ai-wait")
        sent = []

        def call(system, user):
            sent.append(user)
            return ai_reply(system, user)

        with mock.patch("ai.client._call_model", side_effect=call):
            data = self.client.post(reverse("tjobs:analysis_ai", args=[self.vacancy.pk])).json()
        self.assertTrue(data["ok"])
        self.assertIn("COUNTIF va SUMIF", data["html"])
        self.assertEqual(len(sent), 1)
        for private in ("Dilnoza", "Rahimova", "Buxoro", "Ofis Servis"):
            self.assertNotIn(private, sent[0])
        self.assertIn('"birinchi": "Excel"', sent[0])
        # Keyingi ochilishda izoh sessiyadan olinadi, AI qayta chaqirilmaydi.
        with mock.patch("ai.client._call_model", side_effect=AssertionError("chaqirilmasin")):
            page = self.client.get(self.url)
        self.assertContains(page, "COUNTIF va SUMIF")
        self.assertContains(page, "data-match-percent>72%")

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_ai_failure_keeps_code_analysis(self):
        with mock.patch("ai.client._call_model", side_effect=RuntimeError("tarmoq")):
            data = self.client.post(reverse("tjobs:analysis_ai", args=[self.vacancy.pk])).json()
            page = self.client.get(self.url + "?izoh=1")
        self.assertFalse(data["ok"])
        self.assertIn("AI hozir javob bermadi", data["html"])
        self.assertContains(page, "AI izohi: AI hozir javob bermadi")
        self.assertContains(page, "data-match-percent>72%")
        self.assertContains(page, "AI o&#x27;quv rejasini tuzish")

    @override_settings(ANTHROPIC_API_KEY="test-key")
    def test_ai_bad_json_is_not_shown(self):
        with mock.patch("ai.client._call_model", return_value='{"steps": []}'):
            data = self.client.post(reverse("tjobs:analysis_ai", args=[self.vacancy.pk])).json()
        self.assertEqual(data["state"], "failed")


class GuideCountTest(TestCase):
    """Qo'lda tekshirilgan fixture. M = 60·B/n + 30·Ī/100 + 10J, 80 va undan yuqori sanaladi."""

    def setUp(self):
        self.excel = Skill.objects.get(code="excel")          # testi ochiq
        self.electric = Skill.objects.get(code="electric")    # testi ochiq
        self.english = Skill.objects.get(code="english")      # testi yo'q
        self.computer = Skill.objects.get(code="computer")    # testi yo'q
        self.student = Student.objects.create(full_name="Sinov Talaba", region="Samarqand viloyati")
        SkillResult.objects.create(student=self.student, skill=self.excel, level=2, trust=40)
        SkillResult.objects.create(student=self.student, skill=self.english, level=3, trust=60)
        SkillResult.objects.create(student=self.student, skill=self.computer, level=3, trust=25)
        self.employer = Employer.objects.create(name="Sinov MChJ", stir="100000001", region="Samarqand viloyati")
        # Boshqa (demo) korxona vakansiyasi haqiqiy talabaga ko'rinmaydi va sanalmaydi.
        demo = Employer.objects.create(name="Demo MChJ", stir="100000002", is_demo=True)
        self.vacancy("Demo ish", {self.excel: 3}, employer=demo)

    def vacancy(self, title, reqs, region="Samarqand viloyati", remote=False, employer=None):
        v = Vacancy.objects.create(employer=employer or self.employer, title=title, region=region, is_remote=remote)
        for skill, level in reqs.items():
            VacancyRequirement.objects.create(vacancy=v, skill=skill, min_level=level)
        return v

    def test_hand_checked_count(self):
        # Hozir / Excel A2 → B1 dan keyin:
        v1 = self.vacancy("V1", {self.excel: 3})                                # 0+12+10=22 → 60+12+10=82 ✓
        v2 = self.vacancy("V2", {self.excel: 3, self.english: 3})               # 30+15+10=55 → 85 ✓
        self.vacancy("V3", {self.excel: 4})                                     # 22 → 22 (B2 kerak) ✕
        self.vacancy("V4", {self.english: 3}, region="", remote=True)          # 60+18+10=88: hozir ham ✓
        self.vacancy("V5", {self.excel: 2, self.electric: 1}, region="Toshkent viloyati")  # 36; elektrik 1 → 66 ✕
        v6 = self.vacancy("V6", {self.excel: 3, self.computer: 2})              # 49,75→50 → 79,75→80 ✓ (chegara)
        self.vacancy("V7", {self.excel: 3, self.computer: 2}, region="Toshkent viloyati")  # 69,75→70 ✕

        g = guide(self.student)
        self.assertEqual(g.total, 7)
        self.assertEqual(g.passing, 1)
        self.assertEqual(g.best.skill, self.excel)
        self.assertEqual((g.best.level_label, g.best.target_label), ("A2", "B1"))
        self.assertEqual({v.title for v in g.best.gained}, {v1.title, v2.title, v6.title})
        self.assertEqual(g.after, 4)
        # Elektrik 1-daraja hech qaysi vakansiyani 80% ga chiqarmaydi; testi yo'q ko'nikmalar ko'rilmaydi.
        self.assertEqual([o.skill for o in g.options], [self.excel])
        self.assertEqual(g.best.plan_url, "/t/reja/yangi/?skill=excel&to=3")

    def test_count_follows_database(self):
        self.vacancy("V1", {self.excel: 3})
        self.assertEqual(len(guide(self.student).best.gained), 1)
        SkillResult.objects.filter(student=self.student, skill=self.excel).update(level=3)
        g = guide(self.student)
        self.assertIsNone(g.best)
        self.assertEqual((g.passing, g.total), (1, 1))

    def test_no_option_when_nothing_helps(self):
        self.vacancy("V3", {self.excel: 4})
        g = guide(self.student)
        self.assertIsNone(g.best)
        self.assertEqual(g.passing, 0)


class GuideCardTest(TestCase):
    def setUp(self):
        reset_demo()
        self.client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})

    def test_dilnoza_card_on_jobs_page(self):
        # Hozir 80%+: Mijozlar bilan ishlash 93, Ma'lumotlar operatori 91.
        # Excel B1: HR yordamchisi 60+21+10=91, Savdo operatori 60+21,75+10=92. Buxgalter 50 ✕.
        page = self.client.get(reverse("tjobs:student_jobs"))
        self.assertContains(page, "Yo&#x27;l ko&#x27;rsatuvchi")
        self.assertContains(page, "Excel: A2 → B1")
        self.assertContains(page, "<strong data-guide-gained>2 ta</strong>", html=False)
        self.assertContains(page, "<strong data-guide-total>2 → 4 ta</strong>", html=False)
        self.assertContains(page, "HR yordamchisi")
        self.assertContains(page, 'href="/t/reja/yangi/?skill=excel&amp;to=3"')
