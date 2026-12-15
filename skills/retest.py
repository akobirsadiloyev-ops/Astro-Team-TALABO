"""Qayta test qoidasi (TZ «To'lov»): har ko'nikmadan 1-test bepul, keyingisi pullik, darsdan keyingi qayta test bepul.

MVP'da pul yechilmaydi va to'lov ulanmagan: pullik urinishdan oldin «Pullik (demo)» oynasi chiqadi,
talaba «Demo: davom etish» ni bosadi va test odatdagidek boshlanadi.
Mini dars o'tilsa (LessonProgress.certificate_id) shu ko'nikmadan bitta bepul qayta test ochiladi.
U keyingi urinishda bir marta ishlatiladi. Ball va darajani bu qoida o'zgartirmaydi: ularni scoring.py hisoblaydi.
"""

from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone

from learning.models import LessonProgress
from proctoring.models import AuditLog

from . import services
from .models import SkillResult, TestAttempt

FIRST = "first"      # ko'nikmadan birinchi test: bepul
RETEST = "retest"    # mini dars o'tilgan: bepul qayta test
PAID = "paid"        # keyingi urinish pullik: «Pullik (demo)»


@dataclass
class Gate:
    kind: str
    lesson: object = None  # RETEST bo'lsa: bepul qayta testni ochgan LessonProgress

    @property
    def is_free(self):
        return self.kind != PAID

    @property
    def is_paid(self):
        return self.kind == PAID


def had_test(student, skill):
    """Oldin test bo'lganmi. Demo natija (urinishsiz SkillResult) ham oldingi test hisoblanadi."""
    return (
        TestAttempt.objects.filter(student=student, skill=skill).exists()
        or SkillResult.objects.filter(student=student, skill=skill).exists()
    )


def free_retest(student, skill):
    """Ishlatilmagan bepul qayta test: sertifikati bor, hali ishlatilmagan mini dars qatori (eng eskisi)."""
    return (
        LessonProgress.objects.filter(
            plan__student=student, plan__skill=skill, completed_at__isnull=False, retest_used_at__isnull=True
        )
        .exclude(certificate_id="")
        .order_by("completed_at")
        .first()
    )


def gate(student, skill):
    if not had_test(student, skill):
        return Gate(FIRST)
    lesson = free_retest(student, skill)
    if lesson is not None:
        return Gate(RETEST, lesson)
    return Gate(PAID)


def was_free_retest(attempt):
    return LessonProgress.objects.filter(retest_attempt=attempt).exists()


class PaymentRequired(Exception):
    """Pullik urinish, lekin talaba «Pullik (demo)» oynasini tasdiqlamagan."""


@transaction.atomic
def start_attempt(student, skill, session=None, demo_paid=False):
    """Qoidani tekshirib testni boshlaydi. Bepul qayta test shu yerda bir marta ishlatiladi."""
    current = gate(student, skill)
    lesson = None
    if current.kind == RETEST:
        # Ikki so'rov bir vaqtda kelsa, bitta bepul qayta test ikki marta ishlatilmaydi.
        lesson = LessonProgress.objects.select_for_update().filter(pk=current.lesson.pk, retest_used_at__isnull=True).first()
        if lesson is None:
            current = Gate(PAID)
    if current.is_paid and not demo_paid:
        raise PaymentRequired
    attempt = services.start_attempt(student, skill, session=session)
    who = services.actor(student)
    if lesson is not None:
        updated = LessonProgress.objects.filter(pk=lesson.pk, retest_used_at__isnull=True).update(
            retest_used_at=timezone.now(), retest_attempt=attempt
        )
        if updated:
            AuditLog.record(who, "bepul qayta test", f"{skill.code} · urinish #{attempt.pk} · dars #{lesson.pk}")
    elif current.is_paid:
        AuditLog.record(who, "pullik urinish (demo)", f"{skill.code} · urinish #{attempt.pk} · pul yechilmadi")
    return attempt
