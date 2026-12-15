from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Feedback(models.Model):
    student = models.ForeignKey("accounts.Student", verbose_name="talaba", on_delete=models.CASCADE, related_name="feedback")
    attempt = models.ForeignKey("skills.TestAttempt", verbose_name="urinish", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    rating = models.PositiveSmallIntegerField("baho (1–5)", validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField("izoh", blank=True)
    created_at = models.DateTimeField("yuborilgan", auto_now_add=True)

    class Meta:
        verbose_name = "fikr"
        verbose_name_plural = "fikrlar"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.student} · {self.rating}/5"
