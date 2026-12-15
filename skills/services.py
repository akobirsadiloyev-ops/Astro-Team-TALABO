"""Test oqimi: savol tanlash, server timeri, javobni baholash, tab chiqishi va yakun.

To'g'ri javob faqat shu yerda va scoring.py da ishlatiladi, brauzerga public_data() ketadi.
"""

import math
import random

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from proctoring.models import AuditLog

from . import scoring
from .models import AttemptQuestion, SkillResult, TestAttempt


class BankIncomplete(Exception):
    pass


def actor(student):
    return f"talaba #{student.pk} {student}"


def active_attempt(student, skill):
    return TestAttempt.objects.filter(student=student, skill=skill, status=TestAttempt.STATUS_TEST).first()


def pick_questions(student, skill, rng=random):
    """Har darajadan kerakli son. Oldin ko'rsatilgan savollar takrorlanmaydi, bank tugasa qayta aralashadi."""
    seen = set(
        AttemptQuestion.objects.filter(
            attempt__student=student, attempt__skill=skill, shown_at__isnull=False
        ).values_list("question_id", flat=True)
    )
    picked = []
    for level, count in scoring.LEVEL_PLAN.items():
        pool = list(skill.questions.filter(is_active=True, level=level))
        if len(pool) < count:
            raise BankIncomplete(skill.code)
        fresh = [q for q in pool if q.pk not in seen]
        rng.shuffle(fresh)
        chosen = fresh[:count]
        if len(chosen) < count:
            rest = [q for q in pool if q not in chosen]
            rng.shuffle(rest)
            chosen += rest[: count - len(chosen)]
        picked += chosen
    return picked


@transaction.atomic
def start_attempt(student, skill, session=None, rng=random):
    questions = pick_questions(student, skill, rng)
    attempt = TestAttempt.objects.create(student=student, skill=skill, session=session)
    AttemptQuestion.objects.bulk_create(
        [AttemptQuestion(attempt=attempt, question=q, order=i) for i, q in enumerate(questions, start=1)]
    )
    where = f" · OTM seansi #{session.pk}" if session else " · online"
    AuditLog.record(actor(student), "test boshlandi", f"{skill.code} · urinish #{attempt.pk}{where}")
    return attempt


def elapsed_seconds(item, now):
    return (now - item.shown_at).total_seconds()


def is_expired(item, now):
    return elapsed_seconds(item, now) > item.question.time_limit + scoring.TIME_GRACE_SECONDS


def remaining_seconds(item, now=None):
    now = now or timezone.now()
    return max(0, math.ceil(item.question.time_limit - elapsed_seconds(item, now)))


def current_item(attempt, now=None):
    """Joriy savol. Vaqti o'tib ketgan savol 0 ball bilan yopiladi. Savol qolmasa None."""
    now = now or timezone.now()
    pending = attempt.items.select_related("question").filter(answered_at__isnull=True).order_by("order")
    for item in pending:
        if item.shown_at is None:
            item.shown_at = now
            item.save(update_fields=["shown_at"])
            return item
        if is_expired(item, now):
            item.answered_at = now
            item.score = 0.0
            item.save(update_fields=["answered_at", "score"])
            continue
        return item
    return None


def submit_answer(item, answer, timed_out=False, now=None):
    """Vaqt serverda hisoblanadi. Brauzer «vaqt tugadi» desa ham 0 ball (bu faqat ballni pasaytiradi)."""
    if item.answered_at is not None:
        return item
    now = now or timezone.now()
    item.answer = answer
    item.answered_at = now
    if timed_out or is_expired(item, now):
        item.score = 0.0
    else:
        item.score = scoring.score_answer(item.question.type, item.question.data, answer)
    item.save(update_fields=["answer", "answered_at", "score"])
    return item


@transaction.atomic
def finalize(attempt, interview_score=None):
    """Ball, daraja va ishonch balli. Profilga oxirgi yakunlangan natija yoziladi."""
    if attempt.status in (TestAttempt.STATUS_FINISHED, TestAttempt.STATUS_CANCELLED):
        return attempt
    items = attempt.items.select_related("question")
    attempt.points = scoring.total_points((i.question.level, i.score) for i in items)
    test_level = scoring.level_for_points(attempt.points)
    # S = AI suhbat ballari yig'indisi (0–10). None = suhbat o'tkazilmadi, daraja test bo'yicha.
    attempt.interview_score = interview_score
    attempt.level = scoring.final_level(test_level, attempt.interview_score)
    proctored = attempt.session_id is not None
    attempt.trust = scoring.trust_score(attempt.interview_score, attempt.tab_exits, proctored)
    attempt.status = TestAttempt.STATUS_FINISHED
    attempt.finished_at = timezone.now()
    attempt.save()
    SkillResult.objects.update_or_create(
        student=attempt.student,
        skill=attempt.skill,
        defaults={"attempt": attempt, "level": attempt.level, "trust": attempt.trust, "is_proctored": proctored},
    )
    AuditLog.record(actor(attempt.student), "test yakunlandi", f"{attempt.skill.code} · urinish #{attempt.pk}")
    return attempt


def register_tab_exit(attempt):
    """Sahifa ko'rinmay qoldi. Uchinchi marta test bekor bo'ladi."""
    updated = TestAttempt.objects.filter(pk=attempt.pk, status=TestAttempt.STATUS_TEST).update(
        tab_exits=F("tab_exits") + 1
    )
    attempt.refresh_from_db()
    if not updated:
        return attempt
    AuditLog.record(actor(attempt.student), "tabdan chiqish", f"urinish #{attempt.pk} · {attempt.tab_exits}-marta")
    if attempt.tab_exits >= scoring.MAX_TAB_EXITS:
        TestAttempt.objects.filter(pk=attempt.pk, status=TestAttempt.STATUS_TEST).update(
            status=TestAttempt.STATUS_CANCELLED, finished_at=timezone.now()
        )
        attempt.refresh_from_db()
        AuditLog.record(actor(attempt.student), "test bekor qilindi", f"urinish #{attempt.pk} · tabdan 3 marta chiqildi")
    return attempt


def public_data(question):
    """Brauzerga ketadigan qism. correct, answer, value, tolerance va followup bu yerga tushmaydi."""
    data = question.data
    if question.type == "choice":
        options = [{k: o[k] for k in ("text", "svg") if k in o} for o in data.get("options", [])]
        return {
            "options": options,
            "multiple": len(data.get("correct", [])) > 1,
            "image_options": any("svg" in o for o in options),
            "svg": data.get("svg", ""),
        }
    if question.type == "assign":
        slots = [{k: s[k] for k in ("id", "text", "x", "y") if k in s} for s in data.get("slots", [])]
        return {"mode": data.get("mode", "match"), "slots": slots, "cards": list(data.get("cards", [])), "svg": data.get("svg", "")}
    return {"unit": data.get("unit", ""), "svg": data.get("svg", "")}


def parse_answer(question, post):
    """Formadan kelgan javobni saqlanadigan ko'rinishga keltiradi."""
    data = question.data
    if question.type == "choice":
        size = len(data.get("options", []))
        chosen = []
        for raw in post.getlist("option"):
            if raw.isdigit() and int(raw) < size and int(raw) not in chosen:
                chosen.append(int(raw))
        return sorted(chosen)
    if question.type == "assign":
        size = len(data.get("cards", []))
        answer = {}
        for slot in data.get("slots", []):
            raw = post.get(f"slot_{slot['id']}", "")
            if raw.isdigit() and int(raw) < size:
                answer[str(slot["id"])] = int(raw)
        return answer
    return post.get("value", "").strip()[:32]


def start_interview(attempt, request=None):
    """Test tugadi, AI yoqilgan: 2 ta suhbat savoli yaratiladi, holat «interview»."""
    from ai import interview as ai_interview

    from .models import InterviewTurn

    if attempt.status != TestAttempt.STATUS_TEST:
        return attempt
    for order, item in enumerate(ai_interview.pick_items(attempt), start=1):
        InterviewTurn.objects.create(
            attempt=attempt, order=order, question=ai_interview.make_question(item, request=request)
        )
    attempt.status = TestAttempt.STATUS_INTERVIEW
    attempt.save(update_fields=["status"])
    AuditLog.record(actor(attempt.student), "AI suhbat boshlandi", f"urinish #{attempt.pk}")
    return attempt


def answer_turn(turn, answer, request=None, now=None):
    """Javob baholanadi. 90 soniyadan keyin kelgan javob 0 ball. AI ishlamasa ball None qoladi."""
    from ai import interview as ai_interview

    now = now or timezone.now()
    turn.answer = answer[: ai_interview.MAX_CHARS]
    expired = (now - turn.created_at).total_seconds() > ai_interview.SECONDS_PER_QUESTION + scoring.TIME_GRACE_SECONDS
    if expired or len(answer.strip()) < ai_interview.MIN_CHARS:
        turn.score, turn.comment = 0, "Vaqt tugadi yoki javob juda qisqa."
    else:
        items = ai_interview.pick_items(turn.attempt)
        context = items[turn.order - 1].question.text if len(items) >= turn.order else ""
        result = ai_interview.score_answer(turn.question, context, turn.answer, request=request)
        if result is None:
            turn.score, turn.comment = None, "AI baholay olmadi."
        else:
            turn.score, turn.comment = result["score"], result["comment"]
    turn.save(update_fields=["answer", "score", "comment"])
    # Keyingi savolning 90 soniyasi shu paytdan boshlanadi.
    turn.attempt.interview.filter(order__gt=turn.order, comment="").update(created_at=now)
    return turn


def finish_interview(attempt):
    """Barcha savolga javob berilgach: S = ballar yig'indisi. Bittasi baholanmagan bo'lsa S = None."""
    turns = list(attempt.interview.all())
    scores = [t.score for t in turns]
    s = None if not turns or any(x is None for x in scores) else sum(scores)
    return finalize(attempt, interview_score=s)
