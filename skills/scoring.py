"""Test bali, daraja va ishonch balli. Faqat kod hisoblaydi, AI emas.

TZ «Qoidalar → Test» va «Ishonch balli» bo'limlari.
"""

import math

# Savol darajasi: testda nechta va har biri necha ball.
LEVEL_PLAN = {1: 2, 2: 3, 3: 3, 4: 2}
POINTS_BY_LEVEL = {1: 1, 2: 2, 3: 3, 4: 4}
MAX_POINTS = sum(count * POINTS_BY_LEVEL[level] for level, count in LEVEL_PLAN.items())  # 25
QUESTIONS_PER_TEST = sum(LEVEL_PLAN.values())  # 10

# 2–7: A1, 8–13: A2, 14–20: B1, 21–25: B2. 0–1 ballda daraja yo'q.
LEVEL_THRESHOLDS = [(21, 4), (14, 3), (8, 2), (2, 1)]

MAX_TAB_EXITS = 3
# Tarmoq kechikishi uchun server vaqtiga qo'shimcha soniyalar.
TIME_GRACE_SECONDS = 3

# Ishonch balli: I = 5S + max(0, 20 − 10T) + 30N
INTERVIEW_WEIGHT = 5      # AI suhbatning har bali (0–10)
TAB_BONUS = 20            # tabdan chiqmasa beriladigan ball
TAB_PENALTY = 10          # har tab chiqishi shu bonusdan ayiriladi
PROCTOR_BONUS = 30        # OTM nazoratida topshirilgan test
# AI suhbatda shundan past bo'lsa daraja bir pog'ona tushadi.
INTERVIEW_PASS_SCORE = 4

NUMBER_EPSILON = 1e-9


def score_choice(data, answer):
    """Hammasi to'g'ri bo'lsa 1, aks holda 0. answer: tanlangan variantlar indekslari."""
    correct = data.get("correct", [])
    if isinstance(correct, int):
        correct = [correct]
    try:
        chosen = {int(a) for a in (answer or [])}
    except (TypeError, ValueError):
        return 0.0
    return 1.0 if chosen and chosen == set(correct) else 0.0


def score_assign(data, answer):
    """To'g'ri joylar ulushi: 4 tadan 3 tasi to'g'ri bo'lsa 0.75."""
    correct = data.get("answer", {})
    if not correct or not isinstance(answer, dict):
        return 0.0
    right = 0
    for slot, card in correct.items():
        try:
            if answer.get(str(slot)) is not None and int(answer[str(slot)]) == int(card):
                right += 1
        except (TypeError, ValueError):
            continue
    return right / len(correct)


def parse_number(raw):
    if raw is None:
        return None
    text = str(raw).strip().replace(" ", "").replace(",", ".")
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def score_number(data, answer):
    """Aniq yoki ruxsat etilgan xato ichida bo'lsa 1."""
    value = parse_number(answer)
    if value is None or "value" not in data:
        return 0.0
    tolerance = float(data.get("tolerance", 0) or 0)
    return 1.0 if abs(value - float(data["value"])) <= tolerance + NUMBER_EPSILON else 0.0


SCORERS = {"choice": score_choice, "assign": score_assign, "number": score_number}


def score_answer(question_type, data, answer):
    return SCORERS.get(question_type, score_choice)(data, answer)


def question_points(level, fraction):
    """Qiyin savol ko'proq ball beradi: daraja ballini to'g'ri javob ulushiga ko'paytiradi."""
    return POINTS_BY_LEVEL[level] * fraction


def total_points(items):
    """items: (savol darajasi, 0–1 natija) juftlari."""
    return round(sum(question_points(level, fraction or 0) for level, fraction in items), 2)


def level_for_points(points):
    """Ballni darajaga aylantiradi (1–4). 0–1 ballda None: tavakkal bosgan odamga daraja berilmaydi."""
    for threshold, level in LEVEL_THRESHOLDS:
        if points >= threshold:
            return level
    return None


def final_level(test_level, interview_score):
    """AI suhbat 4 balldan past bo'lsa daraja bir pog'ona tushadi. Hech qachon oshmaydi.

    interview_score None: suhbat o'tkazilmagan, daraja test bo'yicha qoladi.
    """
    if test_level is None or interview_score is None or interview_score >= INTERVIEW_PASS_SCORE:
        return test_level
    return test_level - 1 or None


def trust_parts(interview_score, tab_exits, proctored):
    """Ishonch ballining uch qismi. Natija ekrani har qismni alohida ko'rsatadi."""
    s = interview_score or 0
    parts = {
        "interview": INTERVIEW_WEIGHT * s,
        "tabs": max(0, TAB_BONUS - TAB_PENALTY * tab_exits),
        "proctored": PROCTOR_BONUS if proctored else 0,
    }
    parts["total"] = sum(parts.values())
    return parts


def trust_score(interview_score, tab_exits, proctored):
    """I = 5S + max(0, 20 − 10T) + 30N. Suhbat o'tkazilmagan bo'lsa S = 0, shuning uchun nazoratsiz 70 dan oshmaydi."""
    return trust_parts(interview_score, tab_exits, proctored)["total"]
