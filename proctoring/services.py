"""OTM nazorat seansi: 6 xonali aylanuvchi kod, bir xil public IP tekshiruvi, jurnal.

Kod seans sirining HMAC'idan har 60 soniyada yangidan hisoblanadi. Oldingi kod yana
60 soniya qabul qilinadi. Seans ko'pi bilan 60 daqiqa ochiq turadi.
"""

import hashlib
import hmac
import ipaddress
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import AuditLog, ProctorSession

CODE_STEP_SECONDS = 60       # kod shu oraliqda yangilanadi
CODE_DIGITS = 6
PREVIOUS_CODES_ACCEPTED = 1  # oldingi kod yana bitta oraliq qabul qilinadi
SESSION_MINUTES = 60         # seans shundan keyin o'zi yopiladi


def client_ip(request):
    """Haqiqiy public IP. X-Forwarded-For faqat ishonchli proxy (Caddy) dan kelsa o'qiladi."""
    remote = request.META.get("REMOTE_ADDR", "")
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded and remote in settings.TRUSTED_PROXIES:
        # Caddy mijoz IP'sini ro'yxat oxiriga qo'shadi.
        candidate = forwarded.split(",")[-1].strip()
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            pass
    return remote


def proctor_actor(proctor):
    return f"nazoratchi #{proctor.pk} {proctor.full_name}"


def expires_at(session):
    return session.opened_at + timedelta(minutes=SESSION_MINUTES)


def is_open(session, now=None):
    now = now or timezone.now()
    return session.closed_at is None and now < expires_at(session)


def close_expired(session, now=None):
    """60 daqiqa o'tgan seansni avtomatik yopadi."""
    now = now or timezone.now()
    if session.closed_at is None and now >= expires_at(session):
        session.closed_at = expires_at(session)
        session.save(update_fields=["closed_at"])
        AuditLog.record("tizim", "seans muddati tugadi", f"seans #{session.pk}")
    return session


def open_session_for(proctor):
    session = proctor.sessions.filter(closed_at__isnull=True).first()
    if session is not None:
        close_expired(session)
        if session.closed_at is not None:
            return None
    return session


def step(session, now=None):
    """Seans ochilganidan beri nechanchi 60 soniyalik oraliq ketyapti."""
    now = now or timezone.now()
    return int((now - session.opened_at).total_seconds() // CODE_STEP_SECONDS)


def code_for(session, counter):
    """Seans siri va oraliq raqamidan HMAC kod. Sirni bilmasdan keyingi kodni topib bo'lmaydi."""
    digest = hmac.new(session.secret.encode(), str(counter).encode(), hashlib.sha256).digest()
    return str(int.from_bytes(digest[:8], "big") % 10**CODE_DIGITS).zfill(CODE_DIGITS)


def current_code(session, now=None):
    return code_for(session, step(session, now))


def seconds_to_next_code(session, now=None):
    now = now or timezone.now()
    elapsed = (now - session.opened_at).total_seconds()
    return CODE_STEP_SECONDS - int(elapsed % CODE_STEP_SECONDS)


def open_session(proctor, room, ip):
    """Nazoratchining IP'si seansga yoziladi, talaba kodi shu IP bilan solishtiriladi."""
    session = ProctorSession.objects.create(proctor=proctor, room=room[:80], ip=ip, secret=secrets.token_hex(32))
    AuditLog.record(proctor_actor(proctor), "seans ochildi", f"seans #{session.pk} · {session.room} · IP {ip}")
    return session


def close_session(session, proctor):
    if session.closed_at is None:
        session.closed_at = timezone.now()
        session.save(update_fields=["closed_at"])
        AuditLog.record(proctor_actor(proctor), "seans yopildi", f"seans #{session.pk}")
    return session


class CodeRejected(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


def verify_code(code, ip, now=None):
    """Kod to'g'ri (joriy yoki oldingi) va IP nazoratchiniki bilan bir xil bo'lsa seansni qaytaradi."""
    now = now or timezone.now()
    code = "".join(ch for ch in (code or "") if ch.isdigit())
    if len(code) != CODE_DIGITS:
        raise CodeRejected("Seans kodi 6 ta raqamdan iborat.")
    since = now - timedelta(minutes=SESSION_MINUTES)
    for session in ProctorSession.objects.filter(closed_at__isnull=True, opened_at__gt=since):
        counter = step(session, now)
        valid = {code_for(session, c) for c in range(max(0, counter - PREVIOUS_CODES_ACCEPTED), counter + 1)}
        # compare_digest: taqqoslash vaqti orqali kodni taxmin qilib bo'lmasin.
        if any(hmac.compare_digest(code, c) for c in valid):
            # Bir xil public IP: kodni uyda o'tirgan tanishga yuborish foyda bermaydi.
            if ip != session.ip:
                raise CodeRejected("Kod boshqa tarmoqdan kiritildi. Nazoratchi bilan bitta xonada, bitta tarmoqda bo'ling.")
            return session
    raise CodeRejected("Seans kodi noto'g'ri yoki eskirgan. Ekrandagi yangi kodni kiriting.")
