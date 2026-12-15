"""«Taklif»: ish beruvchi reytingdagi nomzodga ish taklif qiladi, talaba qabul qiladi yoki rad etadi.

Model shu yerda, jobs/models.py oxirida import qilinadi (Django topishi uchun).
Ko'rinishlar: jobs/offer_views.py, shablonlar: jobs/_offer_button.html, jobs/_offers_student.html.
"""

from django.db import models

MESSAGE_MAX = 500


class Offer(models.Model):
    STATUS_SENT = "sent"
    STATUS_ACCEPTED = "accepted"
    STATUS_DECLINED = "declined"
    STATUS_CHOICES = [
        (STATUS_SENT, "Taklif yuborildi"),
        (STATUS_ACCEPTED, "Qabul qildi"),
        (STATUS_DECLINED, "Rad etdi"),
    ]
    # Talabaga o'z tilida.
    STUDENT_LABELS = {
        STATUS_SENT: "Javob kutilmoqda",
        STATUS_ACCEPTED: "Qabul qildingiz",
        STATUS_DECLINED: "Rad etdingiz",
    }

    vacancy = models.ForeignKey("jobs.Vacancy", verbose_name="vakansiya", on_delete=models.CASCADE, related_name="offers")
    student = models.ForeignKey("accounts.Student", verbose_name="talaba", on_delete=models.CASCADE, related_name="offers")
    message = models.CharField("xabar", max_length=MESSAGE_MAX, blank=True)
    status = models.CharField("holat", max_length=10, choices=STATUS_CHOICES, default=STATUS_SENT)
    created_at = models.DateTimeField("yuborilgan", auto_now_add=True)
    responded_at = models.DateTimeField("javob berilgan", null=True, blank=True)

    class Meta:
        app_label = "jobs"
        verbose_name = "taklif"
        verbose_name_plural = "takliflar"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["vacancy", "student"], name="unique_offer_vacancy_student"),
        ]

    def __str__(self):
        return f"{self.vacancy} → {self.student}"

    @property
    def is_open(self):
        return self.status == self.STATUS_SENT

    @property
    def student_label(self):
        return self.STUDENT_LABELS[self.status]
