from django.core.validators import MaxValueValidator
from django.db import models

from skills.models import LEVEL_VALIDATORS


class LearningPlan(models.Model):
    """3 haftalik o'quv reja. Darajani o'zgartirmaydi: daraja faqat TALABO testidan chiqadi."""

    SOURCE_AI = "ai"
    SOURCE_TEMPLATE = "template"
    SOURCE_CHOICES = [
        (SOURCE_AI, "AI reja"),
        (SOURCE_TEMPLATE, "Tayyor shablon reja"),
    ]

    student = models.ForeignKey("accounts.Student", verbose_name="talaba", on_delete=models.CASCADE, related_name="plans")
    skill = models.ForeignKey("skills.Skill", verbose_name="ko'nikma", on_delete=models.PROTECT, related_name="+")
    from_level = models.PositiveSmallIntegerField("hozirgi daraja", null=True, blank=True, validators=LEVEL_VALIDATORS)
    to_level = models.PositiveSmallIntegerField("kerakli daraja", validators=LEVEL_VALIDATORS)
    vacancy = models.ForeignKey("jobs.Vacancy", verbose_name="vakansiya", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    # [{"week": 1, "topic": "...", "lessons": [{"id": "1-2", "title": "..."}]}, ...]. Dars id ni server beradi.
    weeks = models.JSONField("haftalar", default=list, blank=True)
    created_at = models.DateTimeField("yaratilgan", auto_now_add=True)
    title = models.CharField("reja nomi", max_length=160, blank=True)
    # AI ishlamasa tayyor shablon reja yoziladi va ekranda shunday deb ko'rsatiladi.
    source = models.CharField("manba", max_length=10, choices=SOURCE_CHOICES, default=SOURCE_AI)

    class Meta:
        verbose_name = "o'quv reja"
        verbose_name_plural = "o'quv rejalar"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.student} · {self.skill}"

    @property
    def is_template(self):
        return self.source == self.SOURCE_TEMPLATE

    @property
    def from_label(self):
        return self.skill.level_label(self.from_level) if self.from_level else "daraja yo'q"

    @property
    def to_label(self):
        return self.skill.level_label(self.to_level)

    def lesson_titles(self):
        """{dars id: nomi} rejadagi tartib bilan."""
        return {lesson["id"]: lesson["title"] for week in self.weeks or [] for lesson in week.get("lessons", [])}


class LessonProgress(models.Model):
    """Rejadagi bitta dars: natija (kod hisoblaydi) va AI yozgan matn (bir marta yaratiladi).

    Mini dars o'tilganda score, completed_at va certificate_id yoziladi. Shu qator bo'lsa
    skills ilovasi bitta bepul qayta test ochadi.
    """

    plan = models.ForeignKey(LearningPlan, verbose_name="reja", on_delete=models.CASCADE, related_name="progress")
    lesson = models.CharField("dars", max_length=60)
    # Eng yaxshi natija, 0–100. Kod hisoblaydi.
    score = models.PositiveSmallIntegerField("natija (%)", null=True, blank=True, validators=[MaxValueValidator(100)])
    completed_at = models.DateTimeField("tugatilgan", null=True, blank=True)
    certificate_id = models.CharField("sertifikat ID", max_length=32, blank=True, db_index=True)
    # AI yaratgan dars: tushuntirish va mashq. Tayyor mini dars matni kodda (learning/content.py).
    explanation = models.TextField("tushuntirish", blank=True)
    # [{"text", "options": [...], "correct": 0}]. To'g'ri javob brauzerga hech qachon yuborilmaydi.
    questions = models.JSONField("mashq savollari", default=list, blank=True)
    generated_at = models.DateTimeField("AI yaratgan", null=True, blank=True)
    # Sertifikatli mini dars bitta bepul qayta test ochadi (skills/retest.py). Ishlatilganda yoziladi.
    retest_used_at = models.DateTimeField("bepul qayta test ishlatilgan", null=True, blank=True)
    retest_attempt = models.ForeignKey(
        "skills.TestAttempt", verbose_name="bepul qayta test urinishi", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="+",
    )

    class Meta:
        verbose_name = "dars natijasi"
        verbose_name_plural = "dars natijalari"
        constraints = [
            models.UniqueConstraint(fields=["plan", "lesson"], name="unique_plan_lesson"),
        ]

    def __str__(self):
        return f"{self.plan} · {self.lesson}"
