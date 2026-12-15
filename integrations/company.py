"""Korxonani STIR bo'yicha tekshirish. Bugun demo, keyin soliq bazasi.

Qolgan kod faqat CompanyRegistry interfeysini biladi. Haqiqiy baza ulanganda
yangi klass yoziladi va .env dagi COMPANY_REGISTRY almashtiriladi.
"""

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

from django.conf import settings
from django.utils.module_loading import import_string

from .demo import demo_data

STIR_RE = re.compile(r"^\d{9}$")


@dataclass(frozen=True)
class Company:
    stir: str
    name: str
    region: str = ""


def normalize_stir(raw):
    """Bo'shliq va chiziqlarni olib tashlaydi. 9 xonali bo'lmasa None."""
    stir = re.sub(r"[\s-]", "", raw or "")
    return stir if STIR_RE.match(stir) else None


class CompanyRegistry(ABC):
    name = ""
    is_demo = False

    @abstractmethod
    def lookup(self, stir):
        """STIR bo'yicha Company qaytaradi, topilmasa None."""

    def suggestions(self):
        return []


class DemoCompanyRegistry(CompanyRegistry):
    """Demo: ro'yxatdagi korxonani nomi bilan qaytaradi, boshqa 9 xonali STIR ham qabul qilinadi."""

    name = "STIR (demo)"
    is_demo = True

    def suggestions(self):
        return [Company(stir=row["stir"], name=row["name"], region=row.get("region", "")) for row in demo_data()["employers"]]

    def lookup(self, stir):
        stir = normalize_stir(stir)
        if not stir:
            return None
        known = next((c for c in self.suggestions() if c.stir == stir), None)
        return known or Company(stir=stir, name=f"Korxona {stir}")


def get_company_registry():
    return import_string(settings.COMPANY_REGISTRY)()
