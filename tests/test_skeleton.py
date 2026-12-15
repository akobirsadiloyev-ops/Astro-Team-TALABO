from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse

from accounts.models import Employer, Student
from integrations.company import DemoCompanyRegistry, normalize_stir
from integrations.identity import ROLE_STUDENT, DemoIdentityProvider
from proctoring.models import AuditLog
from skills.models import Skill, SkillResult


class PagesTest(TestCase):
    def test_public_pages_open(self):
        for name in ["home", "student_login", "employer_login", "proctor_login"]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(f"accounts:{name}")).status_code, 200)

    def test_role_pages_require_login(self):
        self.assertRedirects(self.client.get(reverse("accounts:student_profile")), reverse("accounts:student_login"))
        self.assertRedirects(self.client.get(reverse("jobs:vacancy_new")), reverse("accounts:employer_login"))
        self.assertRedirects(self.client.get(reverse("proctoring:session")), reverse("accounts:proctor_login"))


class RolesInOneSessionTest(TestCase):
    def login_all(self):
        self.client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000001"})
        self.client.post(reverse("accounts:proctor_login"), {"person": "demo-proctor-bdu"})

    def test_three_roles_are_kept_separately(self):
        self.login_all()
        session = self.client.session
        self.assertEqual(Student.objects.get(pk=session["student_id"]).full_name, "Dilnoza Rahimova")
        self.assertEqual(Employer.objects.get(pk=session["employer_id"]).stir, "999000001")
        self.assertIn("proctor_id", session)
        for url in [reverse("accounts:student_profile"), reverse("jobs:vacancy_new"), reverse("proctoring:session")]:
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_logout_of_one_role_keeps_others(self):
        self.login_all()
        self.client.post(reverse("accounts:student_logout"))
        session = self.client.session
        self.assertNotIn("student_id", session)
        self.assertIn("employer_id", session)
        self.assertIn("proctor_id", session)

    def test_demo_students_are_marked_demo(self):
        self.client.post(reverse("accounts:student_login"), {"person": "demo-madina"})
        self.assertTrue(Student.objects.get(external_id="demo-madina").is_demo)

    def test_unknown_person_is_rejected(self):
        self.client.post(reverse("accounts:student_login"), {"person": "boshqa-odam"})
        self.assertNotIn("student_id", self.client.session)

    def test_bad_stir_is_rejected(self):
        self.client.post(reverse("accounts:employer_login"), {"stir": "12345"})
        self.assertNotIn("employer_id", self.client.session)

    def test_logins_are_logged(self):
        self.login_all()
        self.assertEqual(AuditLog.objects.filter(action="kirish").count(), 3)


class IntegrationsTest(TestCase):
    def test_demo_identity(self):
        provider = DemoIdentityProvider()
        self.assertTrue(provider.is_demo)
        self.assertGreaterEqual(len(provider.choices(ROLE_STUDENT)), 4)
        self.assertIsNone(provider.verify("yo'q", ROLE_STUDENT))

    def test_demo_company_registry(self):
        registry = DemoCompanyRegistry()
        self.assertEqual(normalize_stir("999 000 001"), "999000001")
        self.assertIsNone(normalize_stir("99900000A"))
        self.assertEqual(registry.lookup("999000001").name, "Buxoro Ofis Servis MChJ")
        self.assertIsNone(registry.lookup("1234"))


class ReadOnlyAdminTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("admin", "admin@example.com", "test-parol-123")
        self.client.force_login(self.admin)
        skill = Skill.objects.create(code="excel", name="Excel")
        student = Student.objects.create(full_name="Test Talaba")
        self.result = SkillResult.objects.create(student=student, skill=skill, level=2, trust=60)

    def test_results_cannot_be_changed_in_admin(self):
        url = reverse("admin:skills_skillresult_change", args=[self.result.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, {"level": 4, "trust": 100})
        self.assertEqual(response.status_code, 403)
        self.result.refresh_from_db()
        self.assertEqual((self.result.level, self.result.trust), (2, 60))

    def test_readonly_models_have_no_add_or_delete(self):
        for name in ["skills_skillresult", "skills_testattempt", "proctoring_auditlog"]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(f"admin:{name}_add")).status_code, 403)

    def test_audit_log_is_append_only(self):
        entry = AuditLog.record("test", "sinov")
        entry.action = "o'zgardi"
        with self.assertRaises(PermissionDenied):
            entry.save()
        with self.assertRaises(PermissionDenied):
            entry.delete()
