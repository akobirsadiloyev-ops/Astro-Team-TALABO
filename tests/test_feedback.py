"""Natija sahifasidagi fikr: 1–5 baho va izoh."""

from django.contrib import admin
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Student
from feedback.models import Feedback
from skills.models import Skill, TestAttempt


class FeedbackTest(TestCase):
    def setUp(self):
        self.client.post(reverse("accounts:student_try"), {"nickname": "Sinovchi", "consent": "on"})
        self.student = Student.objects.get(full_name="Sinovchi")
        self.attempt = TestAttempt.objects.create(
            student=self.student, skill=Skill.objects.get(code="excel"), status=TestAttempt.STATUS_FINISHED,
            points=15, level=3, trust=20, finished_at=timezone.now(),
        )
        self.result_url = reverse("skills:result", args=[self.attempt.pk])
        self.url = reverse("feedback:submit", args=[self.attempt.pk])

    def test_result_page_shows_form(self):
        response = self.client.get(self.result_url)
        self.assertContains(response, 'id="fikr"')
        self.assertContains(response, self.url)
        self.assertContains(response, 'name="rating"', count=5)

    def test_submit_and_thank_you(self):
        response = self.client.post(self.url, {"rating": "4", "comment": "  Savollar tushunarli edi  "}, follow=True)
        self.assertRedirects(response, self.result_url + "#fikr")
        self.assertContains(response, "Rahmat! Fikringiz qabul qilindi.")
        self.assertContains(response, "Fikringiz uchun rahmat")
        feedback = Feedback.objects.get()
        self.assertEqual((feedback.student, feedback.attempt, feedback.rating, feedback.comment), (self.student, self.attempt, 4, "Savollar tushunarli edi"))

    def test_rating_must_be_1_to_5(self):
        for rating in ["0", "6", "", "abc"]:
            with self.subTest(rating=rating):
                self.client.post(self.url, {"rating": rating})
        self.assertFalse(Feedback.objects.exists())

    def test_one_feedback_per_attempt(self):
        self.client.post(self.url, {"rating": "5"})
        self.client.post(self.url, {"rating": "1"})
        self.assertEqual(list(Feedback.objects.values_list("rating", flat=True)), [5])

    def test_other_students_attempt_is_404(self):
        other = Student.objects.create(full_name="Boshqa", is_demo=False)
        attempt = TestAttempt.objects.create(student=other, skill=self.attempt.skill, status=TestAttempt.STATUS_FINISHED)
        response = self.client.post(reverse("feedback:submit", args=[attempt.pk]), {"rating": "5"})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Feedback.objects.exists())

    def test_requires_student_and_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.client.post(reverse("accounts:student_logout"))
        self.assertRedirects(self.client.post(self.url, {"rating": "5"}), reverse("accounts:student_login"))

    def test_admin_is_read_only(self):
        model_admin = admin.site._registry[Feedback]
        request = RequestFactory().get("/admin/")
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_change_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))
