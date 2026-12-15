from django.core.validators import MaxValueValidator
from django.db import models

from skills.models import LEVEL_VALIDATORS


class LearningPlan(models.Model):
    student = models.ForeignKey("accounts.Student", verbose_name="talaba", on_delete=models.CASCADE, related_name="plans")
    skill = models.ForeignKey("skills.Skill", verbose_name="ko'nikma", on_delete=models.PROTECT, related_name="+")
    from_level = models.PositiveSmallIntegerField("hozirgi daraja", null=True, blank=True, validators=LEVEL_VALIDATORS)
    to_level = models.PositiveSmallIntegerField("kerakli daraja", validators=LEVEL_VALIDATORS)
    vacancy = models.ForeignKey("jobs.Vacancy", verbose_name="vakansiya", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    # [{"week": 1, "topic": "...", "lessons": ["..."]}, ...]
    weeks = models.JSONField("haftalar", default=list, blank=True)
    created_at = models.DateTimeField("yaratilgan", auto_now_add=True)

    class Meta:
        verbose_name = "o'quv reja"
        verbose_name_plural = "o'quv rejalar"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.student} · {self.skill}"


class LessonProgress(models.Model):
    plan = models.ForeignKey(LearningPlan, verbose_name="reja", on_delete=models.CASCADE, related_name="progress")
    lesson = models.CharField("dars", max_length=60)
    score = models.PositiveSmallIntegerField("natija (%)", null=True, blank=True, validators=[MaxValueValidator(100)])
    completed_at = models.DateTimeField("tugatilgan", null=True, blank=True)
    certificate_id = models.CharField("sertifikat ID", max_length=32, blank=True, db_index=True)

    class Meta:
        verbose_name = "dars natijasi"
        verbose_name_plural = "dars natijalari"
        constraints = [
            models.UniqueConstraint(fields=["plan", "lesson"], name="unique_plan_lesson"),
        ]

    def __str__(self):
        return f"{self.plan} · {self.lesson}"
