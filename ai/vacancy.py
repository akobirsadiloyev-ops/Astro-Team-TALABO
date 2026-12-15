"""Ish beruvchining erkin matnidan (yoki ovozidan) vakansiya maydonlarini ajratish.

AI faqat taklif qiladi. Har maydon kod bilan qattiq tekshiriladi: noma'lum ko'nikma,
noto'g'ri daraja, matnda yo'q shahar yoki maosh tashlab yuboriladi va «missing» ro'yxatiga
yoziladi. Formani inson tekshiradi va o'zi joylaydi.
"""

import re

from accounts.regions import REGIONS
from skills.models import Skill

from .client import ask_json

MAX_TEXT = 3000
MAX_REQUIREMENTS = 5  # jobs.forms.MAX_REQUIREMENTS bilan bir xil
SALARY_MIN = 100_000
SALARY_MAX = 1_000_000_000
LEVELS = {"A1": 1, "A2": 2, "B1": 3, "B2": 4}
# Maosh matnda aytilganmi: raqam yoki shu so'zlardan biri bo'lmasa, AI keltirgan maosh to'qilgan hisoblanadi.
SALARY_HINTS = ("million", "mln", "ming", "maosh", "oylik", "so'm", "som", "sum", "dollar", "$")

SYSTEM = (
    "Sen ish e'lonini tahlil qiluvchi yordamchisan. Ish beruvchining matnidan (u ovozdan yozilgan bo'lishi mumkin) "
    "vakansiya maydonlarini ajrat. Faqat shu JSON: "
    '{"title": str|null, "region": str|null, "city": str|null, "is_remote": bool, "salary": int|null, '
    '"requirements": [{"skill": kod, "min_level": "A1".."B2" yoki 1..4}], "missing": [str]}. '
    "Ko'nikmalar (kod: nomi, shkala): {skills}. Boshqa ko'nikma kodini ishlatma; ro'yxatda yo'q ko'nikmani "
    "\"missing\" ga yoz. "
    "So'zdan darajaga: «biladi» = A2, «yaxshi biladi» = B1, «mukammal» = B2; aniq daraja (masalan B1) aytilgan "
    "bo'lsa shuni ol. Kasblar (1–4-daraja) uchun son yoz. "
    "Viloyatni to'liq yoz: «Buxoro viloyati», «Toshkent shahri», «Qoraqalpog'iston Respublikasi». "
    "Shahar yoki tumanni (masalan «Kogon», «G'ijduvon») \"city\" ga yoz, matnda bo'lmasa null. "
    "Maoshni so'mda butun son qil (5 million = 5000000). "
    "Matnda yo'q narsani to'qima: noma'lum maydonni null qoldir va nomini \"missing\" ga yoz. "
    "Jins, yosh, oila va tashqi ko'rinish talablarini tashlab yubor."
)

APOSTROPHES = str.maketrans({c: "'" for c in "‘’ʻʼ`´"})
# Lavozim nomida jins va yosh talabi qolmasin («Kotiba (ayol, 25 yoshgacha)» → «Kotiba»).
BIAS_WORDS = re.compile(r"\b(ayol|erkak|qiz|yigit|xotin-qiz|\d+\s*(?:-\s*\d+\s*)?yosh\w*)\b", re.I)
# AI'ning o'z «missing» ro'yxatidagi forma maydonlari: ularni kod o'zi tekshiradi.
FIELD_KEYS = {"title", "region", "city", "salary", "requirements", "skills", "is_remote",
              "lavozim", "viloyat", "shahar", "maosh", "ko'nikmalar", "ko'nikma"}


def _norm(text):
    """Katta-kichik harf, apostrof turlari va bo'shliqlar farqi yo'qoladi."""
    return " ".join(str(text).translate(APOSTROPHES).casefold().split())


def _plain(text):
    """Solishtirish uchun: faqat harf va raqam (ovoz «G'ijduvon» ni «Gijduvon» deb yozishi mumkin)."""
    return re.sub(r"[^\w ]", "", _norm(text))


def _clean(value, limit):
    if not isinstance(value, str):
        return ""
    return " ".join(value.split()).strip(" .,;:-")[:limit]


def _region(value):
    text = _norm(value) if isinstance(value, str) else ""
    if not text:
        return None
    for region in REGIONS:
        if _norm(region) == text:
            return region
    word = text.split()[0]
    if word.startswith("toshkent"):
        # «Toshkent» shahar ham, viloyat ham bo'lishi mumkin: aniq aytilmasa inson tanlaydi.
        if "shah" in text:
            return "Toshkent shahri"
        if "viloyat" in text:
            return "Toshkent viloyati"
        return None
    if len(word) < 4:
        return None
    found = {r for r in REGIONS if word.startswith(_norm(r).split()[0])}
    return found.pop() if len(found) == 1 else None


def _city(value, source):
    city = _clean(value, 80)
    if len(city) < 2:
        return None
    if any(_norm(r) == _norm(city) for r in REGIONS):
        return None  # viloyat nomi shahar o'rniga kelgan
    first = _plain(city).split()
    if not first or first[0] not in _plain(source):
        return None  # matnda yo'q joy nomi to'qilmaydi
    return city


def _salary(value, source):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, str):
        digits = re.sub(r"[\s ]", "", value)
        value = int(digits) if digits.isdigit() else None
    if not isinstance(value, int) or not SALARY_MIN <= value <= SALARY_MAX:
        return None
    text = _norm(source)
    if not re.search(r"\d", text) and not any(h in text for h in SALARY_HINTS):
        return None  # matnda maosh aytilmagan
    return value


def _level(value):
    """A1–B2, 1–4 yoki «2-daraja» → 1–4. Boshqasi (C1, 5, «yaxshi») → None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, int):
        return value if 1 <= value <= 4 else None
    if isinstance(value, str):
        v = value.strip().upper().replace("-DARAJA", "").strip()
        if v in LEVELS:
            return LEVELS[v]
        if v.isdigit() and 1 <= int(v) <= 4:
            return int(v)
    return None


def _validator(skills, source):
    """skills: {kod: Skill}. Natija forma maydonlari va «missing»: hammasi kod bilan tekshirilgan."""
    by_name = {_norm(s.name): code for code, s in skills.items()}

    def validate(data):
        if not isinstance(data, dict):
            raise ValueError("obyekt emas")
        missing = []
        title = _clean(BIAS_WORDS.sub("", data.get("title") or "") if isinstance(data.get("title"), str) else "", 160)
        title = re.sub(r"\(\s*[,\s]*\)", "", title).strip(" ,") or None
        is_remote = data.get("is_remote") is True
        region = _region(data.get("region"))
        city = _city(data.get("city"), source)
        salary = _salary(data.get("salary"), source)

        reqs, seen = [], set()
        raw_reqs = data.get("requirements")
        for item in raw_reqs if isinstance(raw_reqs, list) else []:
            if not isinstance(item, dict):
                continue
            raw_skill = item.get("skill")
            code = None
            if isinstance(raw_skill, str):
                code = raw_skill if raw_skill in skills else by_name.get(_norm(raw_skill))
            if code is None:
                name = _clean(raw_skill if isinstance(raw_skill, str) else "", 40)
                if name:
                    missing.append(f"{name}: tizimda bunday ko'nikma yo'q")
                continue
            skill = skills[code]
            level = _level(item.get("min_level"))
            if level is None:
                raw_level = _clean(str(item.get("min_level") or ""), 12)
                missing.append(f"{skill.name}: «{raw_level}» darajasi yo'q" if raw_level else f"{skill.name}: daraja")
                continue
            if code in seen:
                continue
            seen.add(code)
            reqs.append({"skill": code, "min_level": skill.level_label(level), "level": level})

        if not title:
            missing.insert(0, "lavozim")
        if not region and not is_remote:
            missing.append("viloyat")
        if salary is None:
            missing.append("maosh")
        if not reqs:
            missing.append("ko'nikmalar")
        if len(reqs) > MAX_REQUIREMENTS:
            missing.append(f"ko'pi bilan {MAX_REQUIREMENTS} ta ko'nikma olindi")
        ai_missing = data.get("missing")
        for item in ai_missing if isinstance(ai_missing, list) else []:
            text = _clean(item, 60)
            if text and _norm(text) not in FIELD_KEYS and not BIAS_WORDS.search(text):
                missing.append(text)
        return {
            "title": title,
            "region": region,
            "city": city,
            "is_remote": is_remote,
            "salary": salary,
            "requirements": reqs[:MAX_REQUIREMENTS],
            "missing": list(dict.fromkeys(missing))[:10],
        }

    return validate


def build_system(skills):
    listed = ", ".join(
        f"{code}: {s.name}, {'A1–B2' if s.scale == Skill.SCALE_CEFR else '1–4-daraja'}" for code, s in sorted(skills.items())
    )
    return SYSTEM.replace("{skills}", listed)


def extract_vacancy(text, request=None):
    """Matn → {title, region, city, is_remote, salary, requirements, missing} yoki AI ishlamasa None."""
    text = (text or "").strip()[:MAX_TEXT]
    if not text:
        return None
    skills = {s.code: s for s in Skill.objects.all()}
    return ask_json(build_system(skills), text, _validator(skills, text), request=request)
