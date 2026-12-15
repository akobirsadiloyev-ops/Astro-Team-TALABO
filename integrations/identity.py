"""Shaxsni aniqlash. Bugun demo ro'yxat, keyin OneID.

Qolgan kod faqat IdentityProvider interfeysini biladi. OneID ulanganda yangi klass
yoziladi va .env dagi IDENTITY_PROVIDER almashtiriladi.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from django.conf import settings
from django.utils.module_loading import import_string

from .demo import demo_data

ROLE_STUDENT = "student"
ROLE_PROCTOR = "proctor"


@dataclass(frozen=True)
class Person:
    external_id: str
    full_name: str
    region: str = ""
    graduation_year: int | None = None
    university: str = ""


class IdentityProvider(ABC):
    name = ""
    is_demo = False

    @abstractmethod
    def choices(self, role):
        """Kirish sahifasida tanlash uchun ro'yxat. OneID'da bo'sh bo'ladi."""

    @abstractmethod
    def verify(self, token, role):
        """Tokenni tekshiradi va Person qaytaradi, bo'lmasa None."""


class DemoIdentityProvider(IdentityProvider):
    name = "OneID (demo)"
    is_demo = True

    def _people(self, role):
        key = "students" if role == ROLE_STUDENT else "proctors"
        return [Person(**{k: v for k, v in row.items() if k in Person.__dataclass_fields__}) for row in demo_data()[key]]

    def choices(self, role):
        return self._people(role)

    def verify(self, token, role):
        return next((p for p in self._people(role) if p.external_id == token), None)


def get_identity_provider():
    return import_string(settings.IDENTITY_PROVIDER)()
