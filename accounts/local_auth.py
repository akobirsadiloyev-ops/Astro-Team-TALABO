"""Haqiqiy foydalanuvchi: ro'yxatdan o'tish va qaytib kirish.

Talaba («O'zim sinab ko'raman») faqat taxallus kiritadi. Qaytib kirish uchun ixtiyoriy PIN qo'yadi.
Ish beruvchi korxona nomi, STIR va parol bilan ro'yxatdan o'tadi (parol AUTH_PASSWORD_VALIDATORS bilan).
PIN ham, parol ham faqat Django xeshi ko'rinishida saqlanadi.
Demo kirish (IdentityProvider, CompanyRegistry) o'zgarmaydi va yonma-yon ishlaydi.
Haqiqiy foydalanuvchi is_demo=False bo'ladi va demo ma'lumotni ko'rmaydi.
Familiya, JSHSHIR, pasport va telefon raqami so'ralmaydi.

Brute-force himoyasi: FAIL_WINDOW ichida bitta IP dan bitta login bo'yicha MAX_FAILS_PER_IP_LOGIN ta,
bitta login bo'yicha jami MAX_FAILS_PER_LOGIN ta yoki bitta IP dan jami MAX_FAILS_PER_IP ta
noto'g'ri urinishdan keyin kirish vaqtincha yopiladi.
Hisob bazada (FailedLogin) yuritiladi, shuning uchun bir nechta gunicorn worker'da ham ishlaydi.
"""

import hashlib
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone

from proctoring.models import AuditLog
from proctoring.services import client_ip

from .models import Credential, FailedLogin

LOGIN_SOURCE = "taxallus va PIN"
EMPLOYER_SOURCE = "STIR va parol"
TRY_SOURCE = "o'zim sinab ko'raman"
FAIL_WINDOW = timedelta(minutes=15)
MAX_FAILS_PER_IP_LOGIN = 5   # bitta IP dan bitta login bo'yicha
MAX_FAILS_PER_LOGIN = 10     # bitta login, har xil IP lardan
# OTM xonasida hamma talaba bitta public IP dan chiqadi: bitta odamning xatosi butun xonani
# yopib qo'ymasligi uchun IP bo'yicha umumiy limit kattaroq.
MAX_FAILS_PER_IP = 30

WRONG_CREDENTIALS = "Taxallus yoki PIN noto'g'ri."
WRONG_EMPLOYER = "STIR yoki parol noto'g'ri."
TOO_MANY_ATTEMPTS = "Juda ko'p noto'g'ri urinish. {minutes} daqiqadan keyin qayta urinib ko'ring."

# Django validator xabarlari o'zbek tilida yo'q: kod bo'yicha o'zimiz yozamiz.
PASSWORD_MESSAGES = {
    "password_too_short": "Parol kamida {min_length} belgidan iborat bo'lsin.",
    "password_too_common": "Bu parol juda oddiy, boshqasini tanlang.",
    "password_entirely_numeric": "Parol faqat raqamdan iborat bo'lmasin.",
    "password_too_similar": "Parol ism yoki loginga juda o'xshash.",
}


def normalize_login(raw):
    """Taxallus yoki STIR: ortiqcha bo'shliqsiz, kichik harfda."""
    return " ".join((raw or "").split()).casefold()


def password_errors(password, login="", full_name="", email=""):
    """Django password validatorlari. Xato bo'lsa o'zbekcha xabarlar ro'yxati, bo'lmasa []."""
    # UserAttributeSimilarityValidator model maydonlarini so'raydi: saqlanmaydigan User beriladi.
    probe = User(username=login[:150], first_name=full_name[:150], email=email[:254])
    try:
        validate_password(password, user=probe)
    except ValidationError as exc:
        messages = []
        for error in exc.error_list:
            template = PASSWORD_MESSAGES.get(error.code)
            messages.append(template.format(**(error.params or {})) if template else error.messages[0])
        return messages
    return []


def login_hash(role, login):
    return hashlib.sha256(f"{role}:{normalize_login(login)}".encode()).hexdigest()


def _recent(now=None):
    return FailedLogin.objects.filter(created_at__gte=(now or timezone.now()) - FAIL_WINDOW)


def is_blocked(ip, role, login):
    recent = _recent()
    same_login = recent.filter(role=role, login_hash=login_hash(role, login))
    if ip and (
        same_login.filter(ip=ip).count() >= MAX_FAILS_PER_IP_LOGIN or recent.filter(ip=ip).count() >= MAX_FAILS_PER_IP
    ):
        return True
    return same_login.count() >= MAX_FAILS_PER_LOGIN


def record_failure(ip, role, login):
    now = timezone.now()
    # Eski yozuvlar kerak emas: jadval o'smasin.
    FailedLogin.objects.filter(created_at__lt=now - FAIL_WINDOW * 4).delete()
    FailedLogin.objects.create(role=role, login_hash=login_hash(role, login), ip=ip or None)


def clear_failures(ip, role, login):
    """Muvaffaqiyatli kirishdan keyin shu IP va shu login juftligi tozalanadi."""
    q = Q(role=role, login_hash=login_hash(role, login))
    if ip:
        q &= Q(ip=ip)
    FailedLogin.objects.filter(q).delete()


def blocked_message():
    return TOO_MANY_ATTEMPTS.format(minutes=int(FAIL_WINDOW.total_seconds() // 60))


def create_credential(role, login, password, owner):
    field = "student" if role == Credential.ROLE_STUDENT else "employer"
    return Credential.objects.create(role=role, login=normalize_login(login), password=make_password(password), **{field: owner})


def authenticate(request, role, login, password):
    """(egasi, None) yoki (None, xato matni). Bloklangan bo'lsa xato matni TOO_MANY_ATTEMPTS."""
    ip = client_ip(request) or None
    login = normalize_login(login)
    if is_blocked(ip, role, login):
        return None, blocked_message()

    credential = Credential.objects.filter(role=role, login=login).select_related("student", "employer").first()
    if credential is None:
        # Login bor-yo'qligi javob vaqtidan bilinmasin.
        make_password(password)
        ok = False
    else:
        def upgrade(raw):
            credential.password = make_password(raw)
            credential.save(update_fields=["password"])

        ok = check_password(password, credential.password, setter=upgrade)

    if not ok:
        record_failure(ip, role, login)
        if is_blocked(ip, role, login):
            AuditLog.record("tizim", "kirish vaqtincha yopildi", f"{dict(Credential.ROLE_CHOICES)[role]} logini, IP {ip or '-'}")
            return None, blocked_message()
        return None, WRONG_CREDENTIALS if role == Credential.ROLE_STUDENT else WRONG_EMPLOYER

    clear_failures(ip, role, login)
    credential.last_login_at = timezone.now()
    credential.save(update_fields=["last_login_at"])
    return credential.owner, None


def has_password(employer_stir):
    """Shu STIR parol bilan ro'yxatdan o'tganmi. Bunday korxonaga demo (faqat STIR) kirish yopiq."""
    return Credential.objects.filter(role=Credential.ROLE_EMPLOYER, employer__stir=employer_stir).exists()
