"""/holat/ sahifasi uchun tekshiruvlar.

Sonlar faqat haqiqiy foydalanuvchilar (is_demo=False) bo'yicha, har safar bazadan sanaladi:
qo'lda yozilgan raqam yo'q, demo odamlar sanalmaydi (TZ: «Haqiqiy foydalanuvchilar»).
Maxfiy qiymat (kalit, parol) va shaxsiy ma'lumot (ism, taxallus, izoh) chiqmaydi.
"""

import subprocess
from fractions import Fraction
from functools import lru_cache

from django.conf import settings
from django.db import DatabaseError, connection
from django.db.models import Avg
from django.utils import timezone

from integrations.company import get_company_registry
from integrations.identity import get_identity_provider
from jobs.matching import round_half_up

UNKNOWN = "noma'lum"
# TZ «Tekshiriladigan taxminlar»: talaba testni oxirigacha topshiradi, muvaffaqiyat kamida 70%.
COMPLETION_TARGET = 70


@lru_cache(maxsize=1)
def app_version():
    """Git qisqa xeshi. git yoki .git bo'lmasa «noma'lum». Jarayon davomida bir marta o'qiladi."""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=settings.BASE_DIR, capture_output=True, text=True, timeout=3, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return UNKNOWN
    version = out.stdout.strip()
    return version if out.returncode == 0 and version else UNKNOWN


def check_database():
    """Oddiy so'rov. Baza javob bersa True."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            return cursor.fetchone() == (1,)
    except DatabaseError:
        return False


def real_counts():
    """Faqat is_demo=False. Bo'linadigan narsa bo'lmasa foiz va o'rtacha None."""
    from feedback.models import Feedback
    from jobs.models import Vacancy
    from skills.models import TestAttempt

    from .models import Employer, Student

    attempts = TestAttempt.objects.filter(student__is_demo=False)
    started = attempts.count()
    finished = attempts.filter(status=TestAttempt.STATUS_FINISHED).count()
    feedback = Feedback.objects.filter(student__is_demo=False)
    avg = feedback.aggregate(avg=Avg("rating"))["avg"]
    return {
        "students": Student.objects.filter(is_demo=False).count(),
        "employers": Employer.objects.filter(is_demo=False).count(),
        "tests_started": started,
        "tests_finished": finished,
        "completion_percent": round_half_up(Fraction(finished * 100, started)) if started else None,
        "feedback_count": feedback.count(),
        "feedback_avg": round(avg, 1) if avg is not None else None,
        "vacancies_active": Vacancy.objects.filter(status=Vacancy.STATUS_ACTIVE, employer__is_demo=False).count(),
    }


def collect():
    db_ok = check_database()
    counts = None
    if db_ok:
        try:
            counts = real_counts()
        except DatabaseError:
            db_ok = False
    identity = get_identity_provider()
    registry = get_company_registry()
    return {
        "ok": db_ok,
        "database": "ok" if db_ok else "xato",
        "version": app_version(),
        "ai": {"configured": bool(settings.ANTHROPIC_API_KEY), "model": settings.AI_MODEL},
        "identity_provider": {"name": identity.name, "demo": identity.is_demo},
        "company_registry": {"name": registry.name, "demo": registry.is_demo},
        "real_users": counts,
        "completion_target": COMPLETION_TARGET,
        "server_time": timezone.localtime().isoformat(timespec="seconds"),
    }
