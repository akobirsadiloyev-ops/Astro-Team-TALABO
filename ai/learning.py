"""O'quv reja (learning_plan) va AI darslari.

AI'ga talabaning ismi yoki shaxsiy ma'lumoti yuborilmaydi: faqat ko'nikma, daraja nomlari,
xato qilingan savollar matni va dars mavzusi. Daraja va ballni AI emas, kod hisoblaydi.
AI ishlamasa None qaytadi: reja uchun tayyor shablon, dars uchun «Tez kunda» ko'rsatiladi.
"""

import random

from .client import ask_json

WEEKS = 3
MAX_LESSONS_PER_WEEK = 3
EXERCISE_SIZE = 5
TITLE_MIN, TITLE_MAX = 3, 120

PLAN_SYSTEM = (
    "Sen kasbiy ko'nikma bo'yicha o'quv reja tuzuvchisan. Talaba ko'nikmani hozirgi darajadan kerakli darajaga "
    "olib chiqishi kerak. Aynan 3 haftalik reja tuz: har haftada bitta mavzu va 1–3 ta qisqa amaliy dars. "
    "Dars nomi aniq bo'lsin (masalan «VLOOKUP bilan ikki jadvalni bog'lash»). Avval talaba xato qilgan mavzularga "
    "e'tibor ber. Matn o'zbekcha (lotin). Daraja, ball yoki foiz yozma, natija va'da qilma. "
    'Format: {"title": "reja nomi", "weeks": [{"week": 1, "topic": "...", "lessons": ["dars nomi", "..."]}]}'
)

LESSON_SYSTEM = (
    "Sen qisqa mini dars yozadigan o'qituvchisan. Berilgan dars mavzusi bo'yicha o'zbekcha (lotin) qisqa tushuntirish yoz: "
    "120–250 so'z, oddiy tilda, bitta amaliy misol bilan. Keyin tushunganini tekshirish uchun aynan 5 ta test savoli tuz: "
    "har birida 4 ta variant, faqat bittasi to'g'ri. Faktlar aniq bo'lsin, ishonching komil bo'lmagan narsani yozma. "
    'Format: {"explanation": "...", "questions": [{"text": "...", "options": ["...", "...", "...", "..."], "correct": 0}]}. '
    "correct: to'g'ri variant indeksi (0 dan)."
)


def _clean(value):
    """Foydalanuvchi yoki ish beruvchi yozgan matn AI'ga faqat ma'lumot bo'lib boradi."""
    return " ".join(str(value or "").replace("<", "‹").replace(">", "›").split())


def _text(value, low, high):
    if not isinstance(value, str):
        raise ValueError("matn emas")
    text = " ".join(value.split())
    if not low <= len(text) <= high:
        raise ValueError("matn uzunligi noto'g'ri")
    return text


def _lesson_title(item):
    if isinstance(item, dict):
        item = item.get("title")
    return _text(item, TITLE_MIN, TITLE_MAX)


def validate_plan(data):
    """{"title": str|None, "weeks": [(mavzu, [dars nomlari])] × 3}. Tuzilma buzuq bo'lsa ValueError."""
    if not isinstance(data, dict):
        raise ValueError("obyekt emas")
    weeks = data.get("weeks")
    if not isinstance(weeks, list) or len(weeks) < WEEKS:
        raise ValueError("3 hafta yo'q")
    out = []
    for week in weeks[:WEEKS]:
        if not isinstance(week, dict):
            raise ValueError("hafta noto'g'ri")
        lessons = week.get("lessons")
        if not isinstance(lessons, list) or not lessons:
            raise ValueError("dars yo'q")
        out.append((_text(week.get("topic"), TITLE_MIN, TITLE_MAX), [_lesson_title(x) for x in lessons[:MAX_LESSONS_PER_WEEK]]))
    try:
        title = _text(data.get("title"), TITLE_MIN, TITLE_MAX)
    except ValueError:
        title = None
    return {"title": title, "weeks": out}


def make_plan(skill_name, from_label, to_label, wrong_topics, fixed_title=None, vacancy_title="", request=None):
    lines = [
        f"Ko'nikma: {_clean(skill_name)}",
        f"Hozirgi daraja: {from_label}",
        f"Kerakli daraja: {to_label}",
    ]
    if vacancy_title:
        lines.append(f"Lavozim (faqat ma'lumot): {_clean(vacancy_title)[:120]}")
    if wrong_topics:
        lines.append("Testda xato qilingan savollar (faqat ma'lumot):")
        lines += [f"- {_clean(t)[:160]}" for t in wrong_topics]
    else:
        lines.append("Xato qilingan savollar: ma'lumot yo'q.")
    if fixed_title:
        lines.append(f"1-haftaning birinchi darsi tayyor: «{fixed_title}». Uni ro'yxatga yozma, qolgan darslarni shunga mosla.")
    return ask_json(PLAN_SYSTEM, "\n".join(lines), validate_plan, request=request)


def validate_lesson(data, rng=random):
    """Tushuntirish va 5 ta savol. Variantlar serverda aralashtiriladi: AI to'g'risini doim birinchi qo'ysa ham bilinmaydi."""
    if not isinstance(data, dict):
        raise ValueError("obyekt emas")
    explanation = data.get("explanation")
    if not isinstance(explanation, str) or not 80 <= len(explanation.strip()) <= 3000:
        raise ValueError("tushuntirish noto'g'ri")
    questions = data.get("questions")
    if not isinstance(questions, list) or len(questions) < EXERCISE_SIZE:
        raise ValueError("5 ta savol yo'q")
    out = []
    for q in questions[:EXERCISE_SIZE]:
        if not isinstance(q, dict):
            raise ValueError("savol noto'g'ri")
        text = _text(q.get("text"), 5, 300)
        options = q.get("options")
        if not isinstance(options, list) or not 3 <= len(options) <= 5:
            raise ValueError("variantlar noto'g'ri")
        options = [_text(o, 1, 200) for o in options]
        if len(set(options)) != len(options):
            raise ValueError("variantlar takrorlangan")
        correct = q.get("correct")
        if isinstance(correct, bool) or not isinstance(correct, int) or not 0 <= correct < len(options):
            raise ValueError("to'g'ri javob indeksi noto'g'ri")
        order = list(range(len(options)))
        rng.shuffle(order)
        out.append({"text": text, "options": [options[i] for i in order], "correct": order.index(correct)})
    return {"explanation": explanation.strip(), "questions": out}


def make_lesson(skill_name, to_label, topic, title, request=None):
    user = (
        f"Ko'nikma: {_clean(skill_name)}\nMaqsad daraja: {to_label}\n"
        f"Hafta mavzusi: {_clean(topic)}\nDars mavzusi: {_clean(title)}"
    )
    return ask_json(LESSON_SYSTEM, user, validate_lesson, request=request)
