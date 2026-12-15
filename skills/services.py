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


# AI suhbat izohlari. Javob berilgan savolda izoh hech qachon bo'sh bo'lmaydi: bo'sh izoh = javob kutilmoqda.
# Kod qo'ygan 0 ball (vaqt yoki uzunlik) AI bahosidan shu matnlar orqali ajratiladi.
TIMEOUT_COMMENT = "Vaqt tugadi: javob 0 ball."
SHORT_COMMENT = "Javob juda qisqa: 0 ball."
UNSCORED_COMMENT = "AI bu javobni baholay olmadi."
NO_COMMENT = "AI izoh yozmadi."
RULE_COMMENTS = {TIMEOUT_COMMENT, SHORT_COMMENT, "Vaqt tugadi yoki javob juda qisqa."}


def start_interview(attempt, request=None):
    """Test tugadi, AI yoqilgan: 2 ta suhbat savoli yaratiladi, holat «interview»."""
    from ai import interview as ai_interview

    from .models import InterviewTurn

    if attempt.status != TestAttempt.STATUS_TEST:
        return attempt
    # Avval ikkala savol tuziladi, keyin yoziladi: 1-savolning 90 soniyasi 2-savolni kutib turgan paytda ketmaydi.
    questions = [ai_interview.make_question(item, request=request) for item in ai_interview.pick_items(attempt)]
    for order, question in enumerate(questions, start=1):
        InterviewTurn.objects.create(attempt=attempt, order=order, question=question)
    attempt.status = TestAttempt.STATUS_INTERVIEW
    attempt.save(update_fields=["status"])
    AuditLog.record(actor(attempt.student), "AI suhbat boshlandi", f"urinish #{attempt.pk}")
    return attempt


def current_turn(attempt):
    """Javob kutilayotgan suhbat savoli yoki None (hammasiga javob berilgan)."""
    return attempt.interview.filter(comment="").order_by("order").first()


def turn_remaining(turn, now=None):
    """Savolga qolgan soniya. Vaqtni server hisoblaydi."""
    from ai import interview as ai_interview

    now = now or timezone.now()
    return max(0, ai_interview.SECONDS_PER_QUESTION - int((now - turn.created_at).total_seconds()))


def answer_turn(turn, answer, request=None, now=None, timed_out=False):
    """Javob baholanadi. 90 soniyadan keyin kelgan yoki juda qisqa javobga kod 0 ball qo'yadi.

    AI ishlamasa ball None qoladi, soxta ball qo'yilmaydi. Bir savolga ikkinchi javob yozilmaydi.
    timed_out: brauzer taymeri tugab o'zi yubordi. Ballga ta'sir qilmaydi, faqat qisqa javob izohini aniqlaydi.
    """
    from ai import interview as ai_interview

    from .models import InterviewTurn

    received = now or timezone.now()
    answer = answer.strip()
    turn.answer = answer[: ai_interview.MAX_CHARS]
    expired = (received - turn.created_at).total_seconds() > ai_interview.SECONDS_PER_QUESTION + scoring.TIME_GRACE_SECONDS
    if expired:
        turn.score, turn.comment = 0, TIMEOUT_COMMENT
    elif len(answer) < ai_interview.MIN_CHARS:
        turn.score, turn.comment = 0, TIMEOUT_COMMENT if timed_out else SHORT_COMMENT
    else:
        items = ai_interview.pick_items(turn.attempt)
        context = items[turn.order - 1].question.text if len(items) >= turn.order else ""
        result = ai_interview.score_answer(turn.question, context, turn.answer, request=request)
        if result is None:
            turn.score, turn.comment = None, UNSCORED_COMMENT
        else:
            turn.score, turn.comment = result["score"], result["comment"] or NO_COMMENT
    # Ikki marta bosilsa yoki ikki so'rov bir vaqtda kelsa, faqat birinchisi yoziladi.
    saved = InterviewTurn.objects.filter(pk=turn.pk, comment="").update(
        answer=turn.answer, score=turn.score, comment=turn.comment
    )
    if not saved:
        turn.refresh_from_db()
        return turn
    # Keyingi savolning 90 soniyasi talaba uni ko'radigan paytdan, ya'ni baholash tugagach boshlanadi.
    shown = now or timezone.now()
    turn.attempt.interview.filter(order__gt=turn.order, comment="").update(created_at=shown)
    return turn


def finish_interview(attempt):
    """Barcha savolga javob berilgach: S = ballar yig'indisi. Bittasi baholanmagan bo'lsa S = None."""
    turns = list(attempt.interview.all())
    scores = [t.score for t in turns]
    s = None if not turns or any(x is None for x in scores) else sum(scores)
    return finalize(attempt, interview_score=s)


def turn_kind(turn):
    """pending: javob kutilmoqda, ai: AI baholadi, rule: kod 0 qo'ydi (vaqt yoki uzunlik), unscored: AI baholay olmadi."""
    if not turn.comment:
        return "pending"
    if turn.score is None:
        return "unscored"
    if turn.score == 0 and turn.comment in RULE_COMMENTS:
        return "rule"
    return "ai"


def turn_data(turn):
    return {
        "order": turn.order,
        "question": turn.question,
        "answer": turn.answer,
        "score": turn.score,
        "comment": turn.comment,
        "kind": turn_kind(turn),
    }


def interview_outcome(attempt):
    """Suhbat yakuni: S, uning ishonch balliga ulushi va daraja qoidasi. Hammasini kod hisoblaydi.

    Suhbat o'tkazilmagan bo'lsa None.
    """
    from ai import interview as ai_interview

    turns = list(attempt.interview.all())
    if not turns:
        return None
    skill = attempt.skill
    s = attempt.interview_score
    pass_score = scoring.INTERVIEW_PASS_SCORE
    test_level = scoring.level_for_points(attempt.points)
    test_label = skill.level_label(test_level) if test_level else None
    level_label = skill.level_label(attempt.level) if attempt.level else "daraja yo'q"
    trust = scoring.trust_parts(s, attempt.tab_exits, attempt.session_id is not None)

    if s is None:
        rule = "unscored"
        missing = sum(1 for t in turns if t.score is None)
        s_text = f"AI {'bitta' if missing == 1 else f'{missing} ta'} javobni baholay olmadi, shuning uchun S hisoblanmadi."
        rule_text = "S yo'q: ishonch balliga 5 × S = 0 qo'shildi, daraja test bo'yicha qoldi"
        rule_text += f" ({test_label})." if test_label else "."
    else:
        s_text = " + ".join(str(t.score) for t in turns) + f" = {s}"
        if test_level is None:
            rule = "no_level"
            rule_text = "Testda daraja berilmadi, suhbat darajani o'zgartirmaydi."
        elif s < pass_score:
            rule = "dropped"
            rule_text = f"S = {s}, bu {pass_score} dan past: daraja bir pog'ona tushdi, {test_label} → {level_label}."
        else:
            rule = "kept"
            rule_text = f"S = {s}, bu {pass_score} dan past emas: daraja o'zgarmadi ({test_label}). AI darajani oshirmaydi."
    return {
        "turns": [turn_data(t) for t in turns],
        "s": s,
        "s_max": len(turns) * ai_interview.MAX_SCORE,
        "s_text": s_text,
        "pass_score": pass_score,
        "trust": trust,
        "trust_text": (
            f"I = 5S + max(0, 20 − 10T) + 30N = {trust['interview']} + {trust['tabs']} + {trust['proctored']}"
            f" = {trust['total']}"
        ),
        "test_level": test_label,
        "level": level_label,
        "rule": rule,
        "rule_text": rule_text,
    }
