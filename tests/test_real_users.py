"""Haqiqiy foydalanuvchi: «O'zim sinab ko'raman» (taxallus + ixtiyoriy PIN), korxona STIR + parol.

Demo kirish o'zgarmaydi. Demo va haqiqiy bir-birining reytingida chiqmaydi.
"""

from django.contrib.auth.hashers import check_password
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts import local_auth
from accounts.demo import reset_demo
from accounts.forms import EmployerRegisterForm, StudentTryForm
from accounts.models import Credential, Employer, FailedLogin, Student
from jobs.matching import rank_candidates
from jobs.models import Vacancy, VacancyRequirement
from proctoring.models import AuditLog
from skills.models import Skill, SkillResult

FAST_HASHER = override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
TRY = reverse("accounts:student_try")
RETURN = reverse("accounts:student_return")


def try_post(nickname="Lola_22", pin="", consent="on"):
    data = {"nickname": nickname, "pin": pin}
    if consent:
        data["consent"] = consent
    return data


class StudentTryTest(TestCase):
    def test_login_page_offers_try_with_consent(self):
        response = self.client.get(reverse("accounts:student_login"))
        self.assertContains(response, "O'zim sinab ko'raman")
        self.assertContains(response, "natija anonim statistikada ishlatiladi")
        self.assertContains(response, "Demo talabalar")

    def test_nickname_only_creates_real_student(self):
        response = self.client.post(TRY, try_post())
        self.assertRedirects(response, reverse("accounts:student_profile"))
        student = Student.objects.get(full_name="Lola_22")
        self.assertFalse(student.is_demo)
        self.assertIsNone(student.external_id)
        self.assertEqual(self.client.session["student_id"], student.pk)
        self.assertFalse(Credential.objects.exists())
        self.assertTrue(AuditLog.objects.filter(action="kirish", actor__contains="Lola_22").exists())

    def test_consent_is_required(self):
        response = self.client.post(TRY, try_post(consent=""))
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "rozilikni belgilang", status_code=400)
        self.assertFalse(Student.objects.exists())

    def test_phone_like_nickname_is_rejected(self):
        for nickname in ["998901234567", "Ali 901234567", "x"]:
            with self.subTest(nickname=nickname):
                self.assertEqual(self.client.post(TRY, try_post(nickname=nickname)).status_code, 400)
        self.assertFalse(Student.objects.exists())

    def test_no_surname_phone_or_jshshir_fields(self):
        fields = set(StudentTryForm().fields) | set(EmployerRegisterForm().fields)
        for banned in ["surname", "last_name", "phone", "jshshir", "pinfl", "passport"]:
            self.assertNotIn(banned, fields)

    def test_pin_is_hashed(self):
        self.client.post(TRY, try_post(pin="583920"))
        credential = Credential.objects.get(role="student", login="lola_22")
        self.assertNotIn("583920", credential.password)
        self.assertTrue(credential.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(check_password("583920", credential.password))

    def test_weak_or_bad_pin_is_rejected(self):
        for pin in ["1234", "0000", "987654", "12a4", "123"]:
            with self.subTest(pin=pin):
                self.assertEqual(self.client.post(TRY, try_post(pin=pin)).status_code, 400)
        self.assertFalse(Student.objects.exists())

    @FAST_HASHER
    def test_nickname_with_pin_must_be_unique(self):
        self.client.post(TRY, try_post(nickname="Lola", pin="583920"))
        self.client.post(reverse("accounts:student_logout"))
        response = self.client.post(TRY, try_post(nickname="  LOLA ", pin="729104"))
        self.assertContains(response, "taxallus band", status_code=400)
        # PIN siz bir xil taxallus mumkin: qaytib kirish yo'q, to'qnashuv ham yo'q.
        self.assertRedirects(self.client.post(TRY, try_post(nickname="Lola")), reverse("accounts:student_profile"))
        self.assertEqual(Student.objects.filter(full_name__iexact="lola").count(), 2)


@FAST_HASHER
class StudentReturnTest(TestCase):
    def setUp(self):
        self.client.post(TRY, try_post(nickname="Lola", pin="583920"))
        self.student = Student.objects.get(full_name="Lola")
        self.client.post(reverse("accounts:student_logout"))

    def test_return_with_pin(self):
        response = self.client.post(RETURN, {"nickname": " lola ", "pin": "583920"})
        self.assertRedirects(response, reverse("accounts:student_profile"))
        self.assertEqual(self.client.session["student_id"], self.student.pk)
        self.assertIsNotNone(Credential.objects.get(student=self.student).last_login_at)

    def test_wrong_pin(self):
        response = self.client.post(RETURN, {"nickname": "Lola", "pin": "111222"})
        self.assertContains(response, "Taxallus yoki PIN noto")
        self.assertNotIn("student_id", self.client.session)
        self.assertEqual(FailedLogin.objects.count(), 1)

    def test_unknown_nickname_gives_same_message(self):
        response = self.client.post(RETURN, {"nickname": "yoq_odam", "pin": "583920"})
        self.assertContains(response, "Taxallus yoki PIN noto")

    def test_brute_force_limit_per_ip_and_login(self):
        for _ in range(local_auth.MAX_FAILS_PER_IP_LOGIN):
            self.client.post(RETURN, {"nickname": "Lola", "pin": "000111"})
        # Limitdan keyin to'g'ri PIN ham qabul qilinmaydi.
        response = self.client.post(RETURN, {"nickname": "Lola", "pin": "583920"})
        self.assertEqual(response.status_code, 429)
        self.assertNotIn("student_id", self.client.session)
        self.assertTrue(AuditLog.objects.filter(action="kirish vaqtincha yopildi").exists())

    def test_same_room_ip_is_not_blocked_by_one_student(self):
        """OTM xonasida hamma bitta IP dan: bitta odamning xatosi boshqa talabani yopmaydi."""
        self.client.post(TRY, try_post(nickname="Aziz", pin="729104"))
        self.client.post(reverse("accounts:student_logout"))
        for _ in range(local_auth.MAX_FAILS_PER_IP_LOGIN):
            self.client.post(RETURN, {"nickname": "Lola", "pin": "000111"})
        response = self.client.post(RETURN, {"nickname": "Aziz", "pin": "729104"})
        self.assertRedirects(response, reverse("accounts:student_profile"))

    def test_brute_force_limit_per_ip_across_logins(self):
        for i in range(local_auth.MAX_FAILS_PER_IP):
            self.client.post(RETURN, {"nickname": f"taxmin{i}", "pin": "000111"})
        response = self.client.post(RETURN, {"nickname": "Lola", "pin": "583920"})
        self.assertEqual(response.status_code, 429)

    def test_brute_force_limit_per_login_from_many_ips(self):
        for i in range(local_auth.MAX_FAILS_PER_LOGIN):
            self.client.post(RETURN, {"nickname": "Lola", "pin": "000111"}, REMOTE_ADDR=f"10.0.0.{i + 1}")
        response = self.client.post(RETURN, {"nickname": "Lola", "pin": "583920"}, REMOTE_ADDR="10.0.1.1")
        self.assertEqual(response.status_code, 429)

    def test_success_clears_failures(self):
        for _ in range(local_auth.MAX_FAILS_PER_IP_LOGIN - 1):
            self.client.post(RETURN, {"nickname": "Lola", "pin": "000111"})
        self.client.post(RETURN, {"nickname": "Lola", "pin": "583920"})
        self.assertEqual(FailedLogin.objects.count(), 0)

    def test_old_failures_do_not_block(self):
        for _ in range(local_auth.MAX_FAILS_PER_IP_LOGIN):
            self.client.post(RETURN, {"nickname": "Lola", "pin": "000111"})
        FailedLogin.objects.update(created_at=FailedLogin.objects.first().created_at - local_auth.FAIL_WINDOW)
        response = self.client.post(RETURN, {"nickname": "Lola", "pin": "583920"})
        self.assertRedirects(response, reverse("accounts:student_profile"))


@FAST_HASHER
class EmployerRegisterTest(TestCase):
    PASSWORD = "Kogon-savdo-2026"

    def register(self, **extra):
        data = {"name": "Kogon Savdo MChJ", "stir": "301234567", "region": "Buxoro viloyati", "password": self.PASSWORD, "password2": self.PASSWORD}
        data.update(extra)
        return self.client.post(reverse("accounts:employer_register"), data)

    def test_register_creates_real_employer(self):
        self.assertRedirects(self.register(), reverse("jobs:vacancy_new"))
        employer = Employer.objects.get(stir="301234567")
        self.assertFalse(employer.is_demo)
        credential = Credential.objects.get(employer=employer)
        self.assertNotEqual(credential.password, self.PASSWORD)
        self.assertTrue(check_password(self.PASSWORD, credential.password))
        self.assertEqual(self.client.session["employer_id"], employer.pk)

    def test_django_password_validators(self):
        response = self.register(password="12345678", password2="12345678")
        self.assertContains(response, "faqat raqamdan")
        self.assertContains(response, "juda oddiy")
        self.assertContains(self.register(password="qisqa", password2="qisqa"), "kamida 8")
        self.assertContains(self.register(password2="boshqa-parol-99"), "bir xil emas")
        self.assertFalse(Employer.objects.exists())

    def test_demo_and_taken_stir_are_rejected(self):
        self.assertContains(self.register(stir="999000001"), "demo korxona")
        Employer.objects.create(name="Bor", stir="301234567", is_demo=True)
        self.assertContains(self.register(), "allaqachon bor")

    def test_password_login_and_wrong_password(self):
        self.register()
        self.client.post(reverse("accounts:employer_logout"))
        url = reverse("accounts:employer_password_login")
        self.assertContains(self.client.post(url, {"stir": "301234567", "password": "notogri-parol"}), "STIR yoki parol noto")
        self.assertNotIn("employer_id", self.client.session)
        self.assertRedirects(self.client.post(url, {"stir": "301 234 567", "password": self.PASSWORD}), reverse("jobs:vacancy_new"))

    def test_stir_only_demo_login_cannot_open_registered_company(self):
        self.register()
        self.client.post(reverse("accounts:employer_logout"))
        self.client.post(reverse("accounts:employer_login"), {"stir": "301234567"})
        self.assertNotIn("employer_id", self.client.session)


class DemoAndRealSeparationTest(TestCase):
    def setUp(self):
        reset_demo()

    def test_demo_login_still_works(self):
        response = self.client.post(reverse("accounts:student_login"), {"person": "demo-dilnoza"})
        self.assertRedirects(response, reverse("accounts:student_profile"))
        self.assertTrue(Student.objects.get(pk=self.client.session["student_id"]).is_demo)
        self.client.post(reverse("accounts:employer_login"), {"stir": "999000003"})
        self.assertTrue(Employer.objects.get(pk=self.client.session["employer_id"]).is_demo)

    def test_real_student_does_not_see_demo_vacancies(self):
        self.client.post(TRY, try_post(nickname="Sinovchi"))
        response = self.client.get(reverse("tjobs:student_jobs"))
        self.assertEqual(response.status_code, 200)
        for title in Vacancy.objects.filter(employer__is_demo=True).values_list("title", flat=True):
            self.assertNotContains(response, title)

    @FAST_HASHER
    def test_rankings_are_separated(self):
        excel = Skill.objects.get(code="excel")
        self.client.post(TRY, try_post(nickname="Sinovchi"))
        real_student = Student.objects.get(full_name="Sinovchi")
        SkillResult.objects.create(student=real_student, skill=excel, level=4, trust=70)

        demo_vacancy = Vacancy.objects.filter(employer__is_demo=True, requirements__skill=excel).first()
        self.assertNotIn(real_student, [m.student for m in rank_candidates(demo_vacancy)])

        real_employer = Employer.objects.create(name="Haqiqiy MChJ", stir="301234567", is_demo=False)
        real_vacancy = Vacancy.objects.create(employer=real_employer, title="Operator", region="Buxoro viloyati")
        VacancyRequirement.objects.create(vacancy=real_vacancy, skill=excel, min_level=3)
        names = [m.student for m in rank_candidates(real_vacancy)]
        self.assertEqual(names, [real_student])

    def test_demo_reset_keeps_real_users(self):
        self.client.post(TRY, try_post(nickname="Sinovchi"))
        reset_demo()
        self.assertTrue(Student.objects.filter(full_name="Sinovchi", is_demo=False).exists())
