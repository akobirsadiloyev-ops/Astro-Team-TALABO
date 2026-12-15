"""seed/questions_*.json fayllarini savol bankiga yuklash.

Excel fayli: level "A1".."B2", correct bitta son, type va skill yozilmagan bo'lishi mumkin.
skill yozilmagan bo'lsa fayl nomidan olinadi: questions_excel.json → excel.
Elektrik fayli: level 1–4, correct ro'yxat, type har doim bor.
Bazada ikkalasi bir xil ko'rinishda saqlanadi.
"""

import json
from collections import Counter

from django.conf import settings
from django.db import transaction

from .models import Question, Skill
from .scoring import LEVEL_PLAN

LEVEL_CODES = {"A1": 1, "A2": 2, "B1": 3, "B2": 4}
BASE_KEYS = {"id", "skill", "level", "type", "text", "time_limit", "followup"}
DEFAULT_TIME = {"choice": 40, "assign": 90, "number": 60}


class SeedError(ValueError):
    pass


def parse_level(raw):
    if isinstance(raw, int) and 1 <= raw <= 4:
        return raw
    text = str(raw).strip().upper()
    if text in LEVEL_CODES:
        return LEVEL_CODES[text]
    if text.isdigit() and 1 <= int(text) <= 4:
        return int(text)
    raise SeedError(f"noma'lum daraja: {raw!r}")


def normalize(raw, default_skill=None):
    """Fayldagi bitta savolni Question maydonlariga aylantiradi va tekshiradi."""
    qid = raw.get("id")
    raw = {**raw, "skill": raw.get("skill") or default_skill}
    if not qid or not raw.get("skill") or not raw.get("text"):
        raise SeedError(f"{qid or '?'}: id, skill va text shart")
    qtype = raw.get("type") or "choice"
    if qtype not in DEFAULT_TIME:
        raise SeedError(f"{qid}: noma'lum type {qtype!r}")
    data = {k: v for k, v in raw.items() if k not in BASE_KEYS}

    if qtype == "choice":
        options = [o if isinstance(o, dict) else {"text": str(o)} for o in data.get("options", [])]
        correct = data.get("correct")
        correct = [correct] if isinstance(correct, int) else list(correct or [])
        if len(options) < 2 or not correct or any(not 0 <= c < len(options) for c in correct):
            raise SeedError(f"{qid}: variantlar yoki to'g'ri javob noto'g'ri")
        data["options"] = options
        data["correct"] = correct
    elif qtype == "assign":
        slots, cards, answer = data.get("slots"), data.get("cards"), data.get("answer")
        if not slots or not cards or not isinstance(answer, dict):
            raise SeedError(f"{qid}: slots, cards va answer shart")
        slot_ids = {str(s["id"]) for s in slots}
        if set(map(str, answer)) != slot_ids or any(not 0 <= int(c) < len(cards) for c in answer.values()):
            raise SeedError(f"{qid}: answer joylar yoki kartalarga mos emas")
        data["answer"] = {str(k): int(v) for k, v in answer.items()}
        data.setdefault("mode", "match")
    elif qtype == "number":
        if "value" not in data:
            raise SeedError(f"{qid}: value shart")

    return {
        "code": qid,
        "skill_code": raw["skill"],
        "level": parse_level(raw.get("level")),
        "type": qtype,
        "text": raw["text"],
        "data": data,
        "time_limit": int(raw.get("time_limit") or DEFAULT_TIME[qtype]),
        "followup": raw.get("followup", ""),
    }


def question_files():
    return sorted(settings.SEED_DIR.glob("questions_*.json"))


@transaction.atomic
def load_questions(paths=None):
    """Savollarni kod bo'yicha qo'shadi yoki yangilaydi. Natija: ogohlantirishlar ro'yxati."""
    skills = {s.code: s for s in Skill.objects.all()}
    warnings = []
    for path in paths or question_files():
        with open(path, encoding="utf-8") as f:
            rows = json.load(f)
        found = Counter()
        expected = path.stem.removeprefix("questions_")
        for raw in rows:
            item = normalize(raw, default_skill=expected)
            skill_code = item.pop("skill_code")
            skill = skills.get(skill_code)
            if skill is None:
                raise SeedError(f"{item['code']}: bazada {skill_code!r} ko'nikmasi yo'q")
            Question.objects.update_or_create(code=item.pop("code"), defaults={**item, "skill": skill})
            found[skill.code] += 1
        if expected in skills and found[expected] == 0:
            other = ", ".join(f"{n} ta {code}" for code, n in found.items()) or "bo'sh"
            warnings.append(f"{path.name} ichida {expected} savoli yo'q ({other}).")
    for skill in Skill.objects.filter(is_active=True):
        missing = bank_missing(skill)
        if missing:
            warnings.append(f"{skill.name}: savol banki to'liq emas, yetmaydi: {missing}.")
    return warnings


def bank_counts(skill):
    counts = Counter(skill.questions.filter(is_active=True).values_list("level", flat=True))
    return {level: counts.get(level, 0) for level in LEVEL_PLAN}


def bank_missing(skill):
    """Bitta test tuzish uchun yetmaydigan savollar, masalan «B1: 2 ta». Hammasi bor bo'lsa bo'sh."""
    counts = bank_counts(skill)
    parts = [
        f"{skill.level_label(level)}: {need - counts[level]} ta"
        for level, need in LEVEL_PLAN.items()
        if counts[level] < need
    ]
    return ", ".join(parts)
