"""Ish beruvchining erkin matnidan (yoki ovozidan) vakansiya maydonlarini ajratish."""

from accounts.regions import REGIONS
from skills.models import Skill

from .client import ask_json

LEVELS = {"A1": 1, "A2": 2, "B1": 3, "B2": 4}

SYSTEM = (
    "Sen ish e'lonini tahlil qiluvchi yordamchisan. Ish beruvchining matnidan vakansiya maydonlarini ajrat. "
    'Faqat shu JSON: {"title": str|null, "region": str|null, "is_remote": bool, "salary": int|null, '
    '"requirements": [{"skill": kod, "min_level": "A1".."B2"}], "missing": [str]}. '
    "Ko'nikma kodlari faqat: {codes}. Darajalar: «biladi» = A2, «yaxshi biladi» = B1, «mukammal» = B2; "
    "aniq daraja (masalan B1) yozilgan bo'lsa shuni ol. Viloyat nomini to'liq yoz (masalan «Buxoro viloyati»). "
    "Maoshni so'mda butun son qil (5 million = 5000000). Matnda yo'q narsani to'qima: noma'lum maydonlarni null qoldir "
    "va nomini \"missing\" ro'yxatiga yoz. Jins, yosh va tashqi ko'rinish talablarini tashlab yubor."
)


def _region(value):
    if not value or not isinstance(value, str):
        return None
    text = value.strip().lower()
    if not text:
        return None
    for region in REGIONS:
        if region.lower() == text:
            return region
    for region in REGIONS:
        first = region.lower().split()[0]
        if text.startswith(first) or first.startswith(text.split()[0]):
            return region
    return None


def _level(value):
    if isinstance(value, bool):
        raise ValueError("daraja noto'g'ri")
    if isinstance(value, int) and 1 <= value <= 4:
        return value
    if isinstance(value, str):
        v = value.strip().upper()
        if v in LEVELS:
            return LEVELS[v]
        if v.isdigit() and 1 <= int(v) <= 4:
            return int(v)
    raise ValueError("daraja noto'g'ri")


def _validator(codes):
    def validate(data):
        if not isinstance(data, dict):
            raise ValueError("obyekt emas")
        title = data.get("title")
        title = title.strip()[:160] if isinstance(title, str) and title.strip() else None
        salary = data.get("salary")
        if isinstance(salary, bool) or not (salary is None or isinstance(salary, int)):
            raise ValueError("maosh noto'g'ri")
        if salary is not None and not 0 < salary <= 1_000_000_000:
            salary = None
        reqs, seen = [], set()
        raw_reqs = data.get("requirements") or []
        if not isinstance(raw_reqs, list):
            raise ValueError("requirements ro'yxat emas")
        for item in raw_reqs:
            if not isinstance(item, dict):
                raise ValueError("talab noto'g'ri")
            code = item.get("skill")
            if code not in codes or code in seen:
                continue
            seen.add(code)
            reqs.append({"skill": code, "min_level": _level(item.get("min_level"))})
        missing = data.get("missing") or []
        if not isinstance(missing, list):
            missing = []
        return {
            "title": title,
            "region": _region(data.get("region")),
            "is_remote": data.get("is_remote") is True,
            "salary": salary,
            "requirements": reqs[:5],
            "missing": [str(m)[:80] for m in missing][:10],
        }

    return validate


def extract_vacancy(text, request=None):
    text = (text or "").strip()[:3000]
    if not text:
        return None
    codes = set(Skill.objects.values_list("code", flat=True))
    system = SYSTEM.replace("{codes}", ", ".join(sorted(codes)))
    return ask_json(system, text, _validator(codes), request=request)
