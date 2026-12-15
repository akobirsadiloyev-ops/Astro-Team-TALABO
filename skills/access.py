"""Testga kirish: bepul 1-test, darsdan keyingi bepul qayta test va «Pullik (demo)» (TZ «To'lov»).

- Har ko'nikmadan 1-test bepul. Faqat haqiqiy TestAttempt sanaladi: demo natija urinish emas.
- Mini dars o'tilsa (learning.LessonProgress: shu talaba va ko'nikma, certificate_id bor, natija ≥ 80)
  bitta bepul qayta test ochiladi. Ishlatilgani FreeRetest bilan yoziladi, ikkinchi marta ochilmaydi.
- Qolgan urinishlar pullik. MVP'da pul yechilmaydi: «Pullik (demo)» oynasi chiqadi, talaba
  «Demo rejimda bepul davom etish» bilan testni boshlaydi va bu jurnalga yoziladi. Demo to'xtamaydi.
  Tasdiqsiz kelgan pullik so'rovni server o'zi boshlamaydi (PaymentRequired).
- Demo natija (urinishsiz SkillResult) oldingi test hisoblanadi faqat sertifikat bilan: TZ 5-qadamda
  Dilnoza mini darsdan keyin qayta testni bepul topshiradi. Sertifikatsiz uning 1-haqiqiy testi bepul.
- Bitta ko'nikma va maqsad daraja uchun sertifikat bitta (learning/services.py), shuning uchun yangi reja
  tuzib bepul qayta testni ko'paytirib bo'lmaydi.
"""

from dataclasses import dataclass

from django.db import IntegrityError, transaction

from proctoring.models import AuditLog

from . import services
from .models import FreeRetest, SkillResult, TestAttempt

FREE_FIRST = "first"
FREE_RETEST = "retest"
PAID = "paid"
LESSON_PASS_SCORE = 80   # mini dars o'tish bali, %
PAYMENT_REQUIRED = "Bu urinish pullik (demo). Davom etish uchun «Demo rejimda bepul davom etish» tugmasini bosing."


class PaymentRequired(Exception):
    """Pullik urinish, lekin «Pullik (demo)» oynasi tasdiqlanmagan: test boshlanmaydi."""


@dataclass
class Access:
    kind: str
    attempts: int = 0     # shu ko'nikmadagi haqiqiy urinishlar soni
    lesson: object = None  # ochilgan, hali ishlatilmagan sertifikat qatori

    @property
    def is_paid(self):
        return self.kind == PAID

    @property
    def is_free_retest(self):
        return self.kind == FREE_RETEST


def unused_lessons(student, skill=None):
    """Bepul qayta test ochgan, hali ishlatilmagan dars natijalari."""
    from learning.models import LessonProgress

    qs = LessonProgress.objects.filter(
        plan__student=student, score__gte=LESSON_PASS_SCORE, free_retest__isnull=True
    ).exclude(certificate_id="")
    if skill is not None:
        qs = qs.filter(plan__skill=skill)
    return qs.order_by("completed_at", "pk")


def free_retest_skill_ids(student):
    return set(unused_lessons(student).values_list("plan__skill_id", flat=True))


def test_access(student, skill):
    """Keyingi urinish qanday ochiladi. Sertifikat qayta test uchun: oldin natija bo'lsa ishlatiladi,
    natija hali yo'q bo'lsa 1-test bepul o'tadi va sertifikat keyingi urinishga saqlanadi."""
    attempts = TestAttempt.objects.filter(student=student, skill=skill).count()
    lesson = unused_lessons(student, skill).first()
    has_result = attempts > 0 or SkillResult.objects.filter(student=student, skill=skill).exists()
    if lesson is not None and has_result:
        return Access(FREE_RETEST, attempts, lesson)
    if attempts == 0:
        return Access(FREE_FIRST, attempts, lesson)
    return Access(PAID, attempts)


def page_context(student, skill):
    """Test boshlash sahifasi uchun: kirish turi, narx matni va bepul yo'l (mini dars rejasi)."""
    from accounts.pricing import price_label

    access = test_access(student, skill)
    result = SkillResult.objects.filter(student=student, skill=skill).first()
    level = result.level if result and result.level else 0
    free_path = f"/t/reja/yangi/?skill={skill.code}&to={level + 1}" if level < 4 else ""
    return {"access": access, "test_price": price_label("student_test"), "free_path": free_path}


def start(student, skill, session=None, demo_confirmed=False):
    """Urinishni boshlaydi va qanday ochilganini yozadi.

    Pullik urinish faqat «Pullik (demo)» tasdiqlansa boshlanadi (demo_confirmed), pul yechilmaydi, jurnalga tushadi.
    Tasdiqsiz bo'lsa PaymentRequired: urinish yaratilmaydi.
    """
    with transaction.atomic():
        access = test_access(student, skill)
        if access.is_paid and not demo_confirmed:
            raise PaymentRequired
        attempt = services.start_attempt(student, skill, session=session)
        who = services.actor(student)
        if access.is_free_retest:
            try:
                with transaction.atomic():
                    FreeRetest.objects.create(lesson=access.lesson, attempt=attempt)
            except IntegrityError:
                # Shu sertifikat parallel so'rovda ishlatib bo'lingan: bu urinish pullik (demo) bo'ladi.
                access = Access(PAID, access.attempts)
                if not demo_confirmed:
                    raise PaymentRequired  # tashqi atomic urinishni ham bekor qiladi
            else:
                AuditLog.record(
                    who, "bepul qayta test",
                    f"{skill.code} · urinish #{attempt.pk} · sertifikat {access.lesson.certificate_id[:8]}…",
                )
        if access.is_paid:
            AuditLog.record(
                who, "pullik test (demo)",
                f"{skill.code} · urinish #{attempt.pk} · {access.attempts + 1}-urinish · «Demo rejimda bepul davom etish» bosildi",
            )
    return attempt, access
