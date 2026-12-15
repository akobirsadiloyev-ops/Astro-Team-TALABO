"""O'quv reja, dars va sertifikat. Natija foizini va o'tganini kod hisoblaydi, AI emas.

Reja darajani o'zgartirmaydi. Mini dars o'tilsa LessonProgress qatoriga score, completed_at va
certificate_id yoziladi: skills ilovasi shu qator bo'yicha bitta bepul qayta test ochadi.
"""

import secrets

from django.db import transaction
from django.utils import timezone

from ai import client as ai_client
from ai import learning as ai_learning
from proctoring.models import AuditLog
from skills import scoring
from skills.models import SkillResult, TestAttempt

from . import content
from .models import LearningPlan, LessonProgress

CEFR_CODES = {"A1": 1, "A2": 2, "B1": 3, "B2": 4}
WRONG_TOPICS_LIMIT = 5

# Ekranda ko'rinadigan holatlar
AI_OFF = "AI ulanmagan"
AI_FAILED = "AI hozir javob bermadi"


def actor(student):
    return f"talaba #{student.pk} {student}"


def current_level(student, skill):
    result = SkillResult.objects.filter(student=student, skill=skill).first()
    return result.level if result else None


def parse_level(raw):
    """«3», «B1», «b1» → 3. Noto'g'ri bo'lsa None."""
    text = str(raw or "").strip().upper()
    if text in CEFR_CODES:
        return CEFR_CODES[text]
    if text.isdigit() and 1 <= int(text) <= 4:
        return int(text)
    return None


def target_level(student, skill, raw_to, vacancy=None):
    """Kerakli daraja: URL dagi «to», bo'lmasa vakansiya talabi, bo'lmasa keyingi daraja."""
    level = parse_level(raw_to)
    if level is None and vacancy is not None:
        req = vacancy.requirements.filter(skill=skill).first()
        level = req.min_level if req else None
    if level is None:
        level = min(4, (current_level(student, skill) or 0) + 1)
    return level


def wrong_topics(student, skill, limit=WRONG_TOPICS_LIMIT):
    """Oxirgi yakunlangan testda xato yoki qisman to'g'ri javob berilgan savollar matni. Demo natijada urinish yo'q."""
    attempt = TestAttempt.objects.filter(student=student, skill=skill, status=TestAttempt.STATUS_FINISHED).first()
    if attempt is None:
        return []
    items = attempt.items.select_related("question").filter(score__lt=1).order_by("-question__level", "order")
    return [item.question.text for item in items[:limit]]


def build_weeks(skill, raw_weeks):
    """[(mavzu, [dars nomlari])] → saqlanadigan haftalar. Dars id ni server beradi, 1-dars tayyor mini dars."""
    fixed = content.fixed_lesson(skill.code)
    weeks = []
    for number, (topic, titles) in enumerate(raw_weeks, start=1):
        lessons = []
        if number == 1 and fixed:
            lessons.append({"id": fixed["id"], "title": fixed["title"]})
        for title in titles:
            if fixed and title.casefold() == fixed["title"].casefold():
                continue
            lessons.append({"id": f"{number}-{len(lessons) + 1}", "title": title})
        weeks.append({"week": number, "topic": topic, "lessons": lessons})
    return weeks


@transaction.atomic
def create_plan(student, skill, to_level, vacancy=None, request=None):
    """Reja va har dars uchun LessonProgress qatori. Natija: (reja, AI ishlamagan bo'lsa sabab yoki None)."""
    from_level = current_level(student, skill)
    from_label = skill.level_label(from_level) if from_level else "daraja yo'q"
    to_label = skill.level_label(to_level)
    fixed = content.fixed_lesson(skill.code)
    reason = None
    data = None
    if not ai_client.is_enabled():
        reason = AI_OFF
    else:
        data = ai_learning.make_plan(
            skill.name, from_label, to_label, wrong_topics(student, skill),
            fixed_title=fixed["title"] if fixed else None,
            vacancy_title=vacancy.title if vacancy else "",
            request=request,
        )
        if data is None:
            reason = AI_FAILED
    if data is not None:
        raw_weeks, title, source = data["weeks"], data["title"], LearningPlan.SOURCE_AI
    else:
        raw_weeks, title, source = content.template_weeks(skill, to_level), None, LearningPlan.SOURCE_TEMPLATE
    plan = LearningPlan.objects.create(
        student=student, skill=skill, from_level=from_level, to_level=to_level, vacancy=vacancy,
        weeks=build_weeks(skill, raw_weeks), title=(title or f"{skill.name}: {from_label} → {to_label}")[:160],
        source=source,
    )
    LessonProgress.objects.bulk_create([LessonProgress(plan=plan, lesson=lesson_id) for lesson_id in plan.lesson_titles()])
    AuditLog.record(actor(student), "o'quv reja tuzildi", f"{skill.code} · reja #{plan.pk} · {plan.get_source_display()}")
    return plan, reason


def lesson_info(progress):
    """Dars nomi, hafta raqami va mavzusi, keyingi dars."""
    plan = progress.plan
    flat = [(week, lesson) for week in plan.weeks for lesson in week["lessons"]]
    for index, (week, lesson) in enumerate(flat):
        if lesson["id"] == progress.lesson:
            nxt = flat[index + 1][1]["id"] if index + 1 < len(flat) else None
            return {"title": lesson["title"], "week": week["week"], "topic": week["topic"], "number": index + 1, "next": nxt}
    return {"title": progress.lesson, "week": None, "topic": "", "number": None, "next": None}


def is_mini(progress):
    return content.is_mini_lesson(progress.lesson)


def has_content(progress):
    return is_mini(progress) or progress.generated_at is not None


def lesson_state(progress):
    """passed: o'tilgan, open: ochiq, generate: AI yaratadi, soon: «Tez kunda» (AI ulanmagan)."""
    if progress.completed_at:
        return "passed"
    if has_content(progress):
        return "open"
    return "generate" if ai_client.is_enabled() else "soon"


def generate_lesson(progress, request=None):
    """AI darsni bir marta yaratadi va saqlaydi. Qayta ochilganda AI chaqirilmaydi. Natija: True yoki sabab."""
    if has_content(progress):
        return True
    if not ai_client.is_enabled():
        return AI_OFF
    info = lesson_info(progress)
    plan = progress.plan
    data = ai_learning.make_lesson(plan.skill.name, plan.to_label, info["topic"], info["title"], request=request)
    if data is None:
        return AI_FAILED
    # Ikki so'rov bir vaqtda kelsa, birinchisi yoziladi.
    LessonProgress.objects.filter(pk=progress.pk, generated_at__isnull=True).update(
        explanation=data["explanation"], questions=data["questions"], generated_at=timezone.now()
    )
    progress.refresh_from_db()
    return True


def exercise(progress):
    """Brauzerga ketadigan mashq: to'g'ri javobsiz."""
    if is_mini(progress):
        return content.public_exercise()
    return [{"type": "choice", "text": q["text"], "options": list(q["options"])} for q in progress.questions]


def answer_key(progress):
    if is_mini(progress):
        return content.MINI_LESSON_EXERCISE
    return [{"type": "choice", "options": q["options"], "correct": q["correct"]} for q in progress.questions]


def read_answers(progress, post):
    """Formadan: q1..qN. Son savolida matn, tanlash savolida variant raqami."""
    answers = []
    for number, question in enumerate(answer_key(progress), start=1):
        raw = post.get(f"q{number}", "").strip()[:32]
        if question["type"] == "choice":
            answers.append(int(raw) if raw.isdigit() and int(raw) < len(question["options"]) else None)
        else:
            answers.append(raw)
    return answers


def check(question, answer):
    """skills/scoring.py dagi baholovchilar: test bilan bir xil qoida."""
    if question["type"] == "choice":
        return answer is not None and scoring.score_choice({"correct": [question["correct"]]}, [answer]) == 1
    return scoring.score_number({"value": question["answer"], "tolerance": 0}, answer) == 1


def percent(correct, total):
    """Butun foiz, 0,5 yuqoriga yaxlitlanadi."""
    return (200 * correct + total) // (2 * total) if total else 0


def target_certificate(plan):
    """Shu talaba, ko'nikma va maqsad daraja uchun berilgan sertifikat. Bittadan ortiq bo'lmaydi."""
    return (
        LessonProgress.objects.filter(
            plan__student_id=plan.student_id, plan__skill_id=plan.skill_id, plan__to_level=plan.to_level
        )
        .exclude(certificate_id="")
        .select_related("plan")
        .order_by("completed_at", "pk")
        .first()
    )


def submit(progress, answers):
    """Mashqni serverda baholaydi. Eng yaxshi natija saqlanadi, 80% dan keyin dars o'tilgan bo'ladi.

    Sertifikat (va u ochadigan bepul qayta test) bitta ko'nikma va bitta maqsad daraja uchun bir marta beriladi:
    yangi reja tuzib, darsni qayta o'tib, bepul qayta testni ko'paytirib bo'lmaydi.
    """
    key = answer_key(progress)
    marks = [check(q, a) for q, a in zip(key, answers)]
    correct = sum(marks)
    score = percent(correct, len(key))
    passed = score >= content.PASS_PERCENT
    with transaction.atomic():
        row = LessonProgress.objects.select_for_update().select_related("plan__student", "plan__skill").get(pk=progress.pk)
        # Bir maqsad uchun parallel ikki reja bir vaqtda sertifikat olmasin (PostgreSQL'da qator qulfi).
        list(LearningPlan.objects.select_for_update().filter(
            student_id=row.plan.student_id, skill_id=row.plan.skill_id, to_level=row.plan.to_level
        ).values_list("pk", flat=True))
        row.score = max(row.score or 0, score)
        if passed and row.completed_at is None:
            row.completed_at = timezone.now()
        new_certificate = passed and is_mini(row) and not row.certificate_id and target_certificate(row.plan) is None
        if new_certificate:
            row.certificate_id = secrets.token_hex(16)
        row.save(update_fields=["score", "completed_at", "certificate_id"])
        if new_certificate:
            AuditLog.record(
                actor(row.plan.student), "modul sertifikati berildi",
                f"{row.plan.skill.code} · reja #{row.plan_id} · {row.certificate_id[:8]}…",
            )
    progress.score, progress.completed_at, progress.certificate_id = row.score, row.completed_at, row.certificate_id
    return {
        "correct": correct,
        "total": len(key),
        "percent": score,
        "passed": passed,
        "wrong": [n for n, ok in enumerate(marks, start=1) if not ok],
        "pass_percent": content.PASS_PERCENT,
    }


def module_name(progress):
    fixed = content.fixed_lesson(progress.plan.skill.code)
    return fixed["module"] if fixed and is_mini(progress) else lesson_info(progress)["title"]
