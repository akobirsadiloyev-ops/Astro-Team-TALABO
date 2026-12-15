from django.core.validators import MaxValueValidator
from django.db import models

from skills.models import LEVEL_VALIDATORS


class Vacancy(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_ACTIVE = "active"
    STATUS_CLOSED = "closed"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Qoralama"),
        (STATUS_ACTIVE, "Faol"),
        (STATUS_CLOSED, "Yopilgan"),
    ]

    employer = models.ForeignKey("accounts.Employer", verbose_name="ish beruvchi", on_delete=models.CASCADE, related_name="vacancies")
    title = models.CharField("lavozim", max_length=160)
    region = models.CharField("viloyat", max_length=80, blank=True)
    # Ko'rsatish uchun: «Kogon», «G'ijduvon». Moslik viloyat bo'yicha hisoblanadi.
    city = models.CharField("shahar yoki tuman", max_length=80, blank=True)
    is_remote = models.BooleanField("masofaviy", default=False)
    salary = models.PositiveBigIntegerField("maosh (so'm)", null=True, blank=True)
    # Jismoniy sharoit (heavy, height, night, outdoor). Ballga aylanmaydi.
    conditions = models.JSONField("ish sharoiti", default=list, blank=True)
    raw_text = models.TextField("ish beruvchi matni", blank=True)
    status = models.CharField("holat", max_length=10, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    created_at = models.DateTimeField("yaratilgan", auto_now_add=True)

    class Meta:
        verbose_name = "vakansiya"
        verbose_name_plural = "vakansiyalar"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class VacancyRequirement(models.Model):
    vacancy = models.ForeignKey(Vacancy, verbose_name="vakansiya", on_delete=models.CASCADE, related_name="requirements")
    skill = models.ForeignKey("skills.Skill", verbose_name="ko'nikma", on_delete=models.PROTECT, related_name="+")
    min_level = models.PositiveSmallIntegerField("kerakli daraja", validators=LEVEL_VALIDATORS)

    class Meta:
        verbose_name = "talab"
        verbose_name_plural = "talablar"
        constraints = [
            models.UniqueConstraint(fields=["vacancy", "skill"], name="unique_vacancy_skill"),
        ]

    def __str__(self):
        return f"{self.skill} {self.skill.level_label(self.min_level)}"


class VacancyQuestion(models.Model):
    vacancy = models.ForeignKey(Vacancy, verbose_name="vakansiya", on_delete=models.CASCADE, related_name="questions")
    text = models.TextField("savol")
    # Busiz savol saqlanmaydi.
    rubric = models.TextField("yaxshi javobda nima bo'lishi kerak")
    order = models.PositiveSmallIntegerField("tartib", default=1)

    class Meta:
        verbose_name = "korxona savoli"
        verbose_name_plural = "korxona savollari"
        ordering = ["vacancy", "order"]

    def __str__(self):
        return self.text[:80]


class Application(models.Model):
    student = models.ForeignKey("accounts.Student", verbose_name="talaba", on_delete=models.CASCADE, related_name="applications")
    vacancy = models.ForeignKey(Vacancy, verbose_name="vakansiya", on_delete=models.CASCADE, related_name="applications")
    # {"heavy": true, "night": false}: nomzodning o'zi bildirgani.
    conditions = models.JSONField("ish sharoitiga javoblar", default=dict, blank=True)
    # K: korxona savollaridagi o'rtacha natija, 0–100.
    question_score = models.FloatField("korxona savollari natijasi", null=True, blank=True, validators=[MaxValueValidator(100)])
    created_at = models.DateTimeField("yuborilgan", auto_now_add=True)

    class Meta:
        verbose_name = "ariza"
        verbose_name_plural = "arizalar"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["student", "vacancy"], name="unique_student_vacancy"),
        ]

    def __str__(self):
        return f"{self.student} → {self.vacancy}"


class VacancyAnswer(models.Model):
    application = models.ForeignKey(Application, verbose_name="ariza", on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(VacancyQuestion, verbose_name="savol", on_delete=models.CASCADE, related_name="answers")
    answer = models.TextField("javob")
    score = models.PositiveSmallIntegerField("ball (0–5)", null=True, blank=True, validators=[MaxValueValidator(5)])
    comment = models.TextField("izoh", blank=True)
    # AI ko'rsatgan, ish beruvchi mezonidan bajarilgan bandlar. Baho bo'lmasa bo'sh.
    met = models.JSONField("bajarilgan mezonlar", default=list, blank=True)

    class Meta:
        verbose_name = "korxona savoliga javob"
        verbose_name_plural = "korxona savollariga javoblar"

    def __str__(self):
        return f"{self.application} · {self.question_id}"


# «Taklif» modeli alohida modulda: jobs/offers.py. Django topishi uchun shu yerda import qilinadi.
from .offers import Offer  # noqa: E402,F401
