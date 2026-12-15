"""Talaba uchun ishlar ro'yxati va ariza (ish sharoiti va korxona savollari bilan)."""

import time

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from accounts.session import role_required
from ai.answers import score_answer
from skills.models import SkillResult

from .forms import condition_label, known_conditions
from .matching import ANSWER_MAX, TRUST_MAX, build_match
from .models import Application, Vacancy, VacancyAnswer

ANSWER_MIN_CHARS = 30
ANSWER_MAX_CHARS = 300
ANSWER_SECONDS = 90      # har savolga; vaqtni server hisoblaydi
SUBMIT_GRACE_SECONDS = 20  # vaqt tugagach «Ariza yuborish»ni bosish va tarmoq uchun

READY, NOT_READY = "1", "0"
TIME_UP = "Vaqt tugadi. Javoblar qabul qilinmadi: vaqt qaytadan boshlandi, javobni qayta yozing."
NO_WINDOW = "Sahifa eskirgan. Savollarni qayta oching."


def visible_vacancies(student):
    """Demo talaba faqat demo korxonalar vakansiyalarini ko'radi."""
    qs = Vacancy.objects.select_related("employer").prefetch_related("requirements__skill")
    return qs.filter(status=Vacancy.STATUS_ACTIVE, employer__is_demo=student.is_demo)


@role_required("student")
def student_jobs(request, student):
    results = {r.skill_id: r for r in SkillResult.objects.filter(student=student).select_related("skill", "attempt")}
    applied = set(Application.objects.filter(student=student).values_list("vacancy_id", flat=True))
    cards = []
    for vacancy in visible_vacancies(student):
        requirements = list(vacancy.requirements.all())
        cards.append({"vacancy": vacancy, "match": build_match(student, requirements, results, vacancy), "applied": vacancy.pk in applied})
    cards.sort(key=lambda c: (-c["match"].raw, c["vacancy"].title))
    return render(request, "jobs/student_jobs.html", {"student": student, "cards": cards})


# ---------- Ariza vaqti: sessiyada boshlanish vaqti, server tekshiradi ----------

def _timer_key(vacancy):
    return f"ariza_start_{vacancy.pk}"


def _time_limit(questions):
    return ANSWER_SECONDS * len(questions)


def _start_timer(request, vacancy, questions, now):
    """Sahifa ochilganda vaqt boshlanadi. Vaqt ichida qayta ochish vaqtni uzaytirmaydi.

    Natija: (boshlangan vaqt, yangidan boshlandimi).
    """
    key = _timer_key(vacancy)
    started = request.session.get(key)
    if started is None or now - started > _time_limit(questions):
        request.session[key] = now
        return now, True
    return started, False


def _remaining(started, questions, now):
    return max(0, int(round(started + _time_limit(questions) - now)))


def _score_answers(questions, answers, request):
    """Har javobga AI bahosi yoki None. AI xatosi arizani to'xtatmaydi."""
    scored = {}
    for q in questions:
        try:
            scored[q.pk] = score_answer(q.text, q.rubric, answers[q.pk], request=request)
        except Exception:  # noqa: BLE001 — AI qismi hech qachon arizani yiqitmaydi
            scored[q.pk] = None
    return scored


@role_required("student")
def apply(request, student, vacancy_id):
    vacancy = get_object_or_404(visible_vacancies(student), pk=vacancy_id)
    questions = list(vacancy.questions.all())
    previous = Application.objects.filter(student=student, vacancy=vacancy).first()
    cond_values = {c: request.POST.get(f"cond_{c}", "") for c in known_conditions(vacancy.conditions)}
    answer_values = {q.pk: (request.POST.get(f"q_{q.pk}") or "").strip() for q in questions}
    errors = []
    now = time.time()

    if request.method == "POST":
        started = request.session.get(_timer_key(vacancy)) if questions else None
        if questions and started is None:
            errors.append(NO_WINDOW)
        elif questions and now > started + _time_limit(questions) + SUBMIT_GRACE_SECONDS:
            errors.append(TIME_UP)
            request.session.pop(_timer_key(vacancy), None)
            answer_values = {q.pk: "" for q in questions}
        else:
            for code, value in cond_values.items():
                if value not in (READY, NOT_READY):
                    errors.append(f"«{condition_label(code)}»: «Tayyorman» yoki «Tayyor emasman»ni tanlang.")
            for i, q in enumerate(questions, start=1):
                if not ANSWER_MIN_CHARS <= len(answer_values[q.pk]) <= ANSWER_MAX_CHARS:
                    errors.append(f"{i}-savol: javob {ANSWER_MIN_CHARS}–{ANSWER_MAX_CHARS} belgi bo'lishi kerak.")
        if not errors:
            scored = _score_answers(questions, answer_values, request)
            with transaction.atomic():
                Application.objects.filter(student=student, vacancy=vacancy).delete()
                application = Application.objects.create(
                    student=student, vacancy=vacancy, conditions={c: v == READY for c, v in cond_values.items()}
                )
                for q in questions:
                    result = scored[q.pk]
                    VacancyAnswer.objects.create(
                        application=application, question=q, answer=answer_values[q.pk],
                        score=result["score"] if result else None,
                        comment=result["comment"] if result else "",
                        met=result["met"] if result else [],
                    )
                # K faqat hamma javob baholanganda; bittasi baholanmasa nomzod «Javob kutilmoqda»da.
                scores = [scored[q.pk]["score"] for q in questions if scored[q.pk]]
                if questions and len(scores) == len(questions):
                    application.question_score = sum(scores) * TRUST_MAX / (len(scores) * ANSWER_MAX)
                    application.save(update_fields=["question_score"])
            request.session.pop(_timer_key(vacancy), None)
            if questions and application.question_score is None:
                messages.warning(
                    request,
                    "Ariza yuborildi. AI hozir javob bermadi: javobingiz saqlandi, lekin baholanmadi. "
                    "Ish beruvchi sizni «Javob kutilmoqda» guruhida ko'radi, soxta baho qo'yilmaydi.",
                )
            elif questions:
                messages.success(request, "Ariza yuborildi. AI javobingizni ish beruvchi mezoni bo'yicha baholadi.")
            else:
                messages.success(request, "Ariza yuborildi.")
            return redirect("tjobs:student_jobs")

    started, restarted = _start_timer(request, vacancy, questions, now) if questions else (now, False)
    if restarted and request.method == "POST":
        # Vaqt yangidan boshlansa, eski matn qaytarilmaydi: aks holda vaqt uzayib ketadi.
        answer_values = {q.pk: "" for q in questions}
    return render(request, "jobs/apply.html", {
        "student": student, "vacancy": vacancy, "previous": previous, "errors": errors,
        "conditions": [{"code": c, "label": condition_label(c), "value": v} for c, v in cond_values.items()],
        "questions": [
            {"q": q, "value": answer_values[q.pk], "field": f"q_{q.pk}", "mic_id": f"q_{q.pk}-mic"} for q in questions
        ],
        "min_chars": ANSWER_MIN_CHARS, "max_chars": ANSWER_MAX_CHARS, "seconds_per_question": ANSWER_SECONDS,
        "time_limit": _time_limit(questions), "remaining": _remaining(started, questions, now),
    })
