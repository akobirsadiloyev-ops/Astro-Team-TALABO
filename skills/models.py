from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

LEVEL_VALIDATORS = [MinValueValidator(1), MaxValueValidator(4)]
CEFR_LABELS = {1: "A1", 2: "A2", 3: "B1", 4: "B2"}


class Skill(models.Model):
    SCALE_CEFR = "cefr"
    SCALE_GRADE = "grade"
    SCALE_CHOICES = [
        (SCALE_CEFR, "A1–B2"),
        (SCALE_GRADE, "1–4-daraja"),
    ]

    code = models.SlugField("kod", max_length=40, unique=True)
    name = models.CharField("nomi", max_length=80)
    scale = models.CharField("shkala", max_length=10, choices=SCALE_CHOICES, default=SCALE_CEFR)
    # Talaba uchun test ochiqmi. Testi yo'q ko'nikma ham vakansiya talabida ishlatiladi.
    is_active = models.BooleanField("test ochiq", default=True)

    class Meta:
        verbose_name = "ko'nikma"
        verbose_name_plural = "ko'nikmalar"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def level_label(self, level):
        """Bazada daraja 1–4 son, ekranda A1–B2 yoki «2-daraja»."""
        if not level:
            return "—"
        if self.scale == self.SCALE_CEFR:
            return CEFR_LABELS.get(level, str(level))
        return f"{level}-daraja"


class Question(models.Model):
    TYPE_CHOICE = "choice"
    TYPE_ASSIGN = "assign"
    TYPE_NUMBER = "number"
    TYPE_CHOICES = [
        (TYPE_CHOICE, "Tanlash"),
        (TYPE_ASSIGN, "Joylashtirish"),
        (TYPE_NUMBER, "Son kiritish"),
    ]

    skill = models.ForeignKey(Skill, verbose_name="ko'nikma", on_delete=models.PROTECT, related_name="questions")
    # Seed fayldagi id, masalan "excel-16". Qayta yuklashda takrorlanmasligi uchun.
    code = models.CharField("kod", max_length=40, unique=True)
    level = models.PositiveSmallIntegerField("daraja (1–4)", validators=LEVEL_VALIDATORS)
    type = models.CharField("turi", max_length=10, choices=TYPE_CHOICES, default=TYPE_CHOICE)
    text = models.TextField("savol matni")
    # Variantlar, rasm, joylar, kartalar va to'g'ri javob. Brauzerga to'liq yuborilmaydi.
    data = models.JSONField("ma'lumot", default=dict, blank=True)
    time_limit = models.PositiveSmallIntegerField("vaqt (soniya)", default=40)
    followup = models.TextField("AI suhbat uchun zaxira savol", blank=True)
    is_active = models.BooleanField("faol", default=True)

    class Meta:
        verbose_name = "savol"
        verbose_name_plural = "savollar"
        ordering = ["skill", "level", "code"]

    def __str__(self):
        return f"{self.code}: {self.text[:60]}"


class TestAttempt(models.Model):
    STATUS_TEST = "test"
    STATUS_INTERVIEW = "interview"
    STATUS_FINISHED = "finished"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_TEST, "Test jarayonida"),
        (STATUS_INTERVIEW, "AI suhbat"),
        (STATUS_FINISHED, "Yakunlangan"),
        (STATUS_CANCELLED, "Bekor qilingan"),
    ]

    student = models.ForeignKey("accounts.Student", verbose_name="talaba", on_delete=models.CASCADE, related_name="attempts")
    skill = models.ForeignKey(Skill, verbose_name="ko'nikma", on_delete=models.PROTECT, related_name="attempts")
    session = models.ForeignKey(
        "proctoring.ProctorSession",
        verbose_name="OTM seansi",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attempts",
    )
    status = models.CharField("holat", max_length=12, choices=STATUS_CHOICES, default=STATUS_TEST)
    # assign savolida qisman ball bo'ladi (masalan 0.75 × 2 = 1.5), shuning uchun kasr son.
    points = models.FloatField("test bali", default=0)
    tab_exits = models.PositiveSmallIntegerField("tabdan chiqishlar", default=0)
    # None: AI suhbat o'tkazilmagan.
    interview_score = models.PositiveSmallIntegerField("suhbat bali (0–10)", null=True, blank=True)
    level = models.PositiveSmallIntegerField("daraja", null=True, blank=True)
    trust = models.PositiveSmallIntegerField("ishonch balli", null=True, blank=True)
    started_at = models.DateTimeField("boshlangan", auto_now_add=True)
    finished_at = models.DateTimeField("tugagan", null=True, blank=True)

    class Meta:
        verbose_name = "test urinishi"
        verbose_name_plural = "test urinishlari"
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.student} · {self.skill} · {self.get_status_display()}"

    @property
    def interview_note(self):
        """S yo'q bo'lsa nega: AI ulanmagani uchun suhbat o'tkazilmagan yoki AI javobni baholay olmagan."""
        if self.interview_score is not None or self.status != self.STATUS_FINISHED:
            return ""
        if self.interview.exists():
            return "AI suhbat baholanmadi: AI javob bermadi"
        return "AI suhbat o'tkazilmadi: AI ulanmagan"


class AttemptQuestion(models.Model):
    attempt = models.ForeignKey(TestAttempt, verbose_name="urinish", on_delete=models.CASCADE, related_name="items")
    question = models.ForeignKey(Question, verbose_name="savol", on_delete=models.PROTECT, related_name="+")
    order = models.PositiveSmallIntegerField("tartib")
    shown_at = models.DateTimeField("ko'rsatilgan", null=True, blank=True)
    answered_at = models.DateTimeField("javob berilgan", null=True, blank=True)
    answer = models.JSONField("javob", null=True, blank=True)
    score = models.FloatField("natija (0–1)", null=True, blank=True)

    class Meta:
        verbose_name = "urinish savoli"
        verbose_name_plural = "urinish savollari"
        ordering = ["attempt", "order"]
        constraints = [
            models.UniqueConstraint(fields=["attempt", "order"], name="unique_attempt_order"),
        ]

    def __str__(self):
        return f"{self.attempt_id} · {self.order}"


class InterviewTurn(models.Model):
    attempt = models.ForeignKey(TestAttempt, verbose_name="urinish", on_delete=models.CASCADE, related_name="interview")
    order = models.PositiveSmallIntegerField("tartib", default=1)
    question = models.TextField("AI savoli")
    answer = models.TextField("javob", blank=True)
    score = models.PositiveSmallIntegerField("ball (0–5)", null=True, blank=True)
    comment = models.TextField("izoh", blank=True)
    created_at = models.DateTimeField("yaratilgan", auto_now_add=True)

    class Meta:
        verbose_name = "AI suhbat savoli"
        verbose_name_plural = "AI suhbat savollari"
        ordering = ["attempt", "order"]

    def __str__(self):
        return f"{self.attempt_id} · {self.order}"


class SkillResult(models.Model):
    """Profilga yozilgan natija: oxirgi yakunlangan test. Faqat tizim yozadi."""

    student = models.ForeignKey("accounts.Student", verbose_name="talaba", on_delete=models.CASCADE, related_name="skill_results")
    skill = models.ForeignKey(Skill, verbose_name="ko'nikma", on_delete=models.PROTECT, related_name="results")
    # Demo ma'lumotda test urinishi bo'lmasligi mumkin.
    attempt = models.ForeignKey(TestAttempt, verbose_name="urinish", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    # None: oxirgi testda 0–1 ball, daraja berilmagan.
    level = models.PositiveSmallIntegerField("daraja", null=True, blank=True, validators=LEVEL_VALIDATORS)
    trust = models.PositiveSmallIntegerField("ishonch balli", validators=[MaxValueValidator(100)])
    is_proctored = models.BooleanField("OTM nazoratida", default=False)
    updated_at = models.DateTimeField("yangilangan", auto_now=True)

    class Meta:
        verbose_name = "ko'nikma natijasi"
        verbose_name_plural = "ko'nikma natijalari"
        ordering = ["student", "skill"]
        constraints = [
            models.UniqueConstraint(fields=["student", "skill"], name="unique_student_skill_result"),
        ]

    def __str__(self):
        return f"{self.student} · {self.skill} · {self.level_label}"

    @property
    def level_label(self):
        return self.skill.level_label(self.level)


class FreeRetest(models.Model):
    """Mini dars sertifikati ochgan bepul qayta test qaysi urinishda ishlatilgani.

    learning.LessonProgress qatori (shu talaba va ko'nikma, certificate_id bor, natija ≥ 80) bitta bepul
    qayta test ochadi. OneToOne: bitta sertifikat ikki marta ishlatilmaydi, bitta urinish ikki sertifikat olmaydi.
    """

    lesson = models.OneToOneField(
        "learning.LessonProgress", verbose_name="dars natijasi", on_delete=models.CASCADE, related_name="free_retest"
    )
    attempt = models.OneToOneField(TestAttempt, verbose_name="urinish", on_delete=models.CASCADE, related_name="free_retest")
    used_at = models.DateTimeField("ishlatilgan", auto_now_add=True)

    class Meta:
        verbose_name = "bepul qayta test"
        verbose_name_plural = "bepul qayta testlar"
        ordering = ["-used_at"]

    def __str__(self):
        return f"{self.attempt} · sertifikat {self.lesson.certificate_id[:8]}"
