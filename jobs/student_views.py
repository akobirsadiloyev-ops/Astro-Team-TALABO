"""Talaba uchun ishlar ro'yxati va ariza (korxona savollari bilan)."""

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from accounts.session import role_required
from ai.answers import score_answer
from skills.models import SkillResult

from .matching import ANSWER_MAX, TRUST_MAX, build_match
from .models import Application, Vacancy, VacancyAnswer

ANSWER_MIN_CHARS = 30
ANSWER_MAX_CHARS = 300
ANSWER_SECONDS = 90

CONDITION_LABELS = {
    "height": "Balandlikda ishlash",
    "heavy": "Og'ir yuk ko'tarish",
    "night": "Tungi smena",
    "travel": "Safarlar",
    "outdoor": "Ochiq havoda ishlash",
}


def condition_label(code):
    return CONDITION_LABELS.get(code, code)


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


@role_required("student")
def apply(request, student, vacancy_id):
    vacancy = get_object_or_404(visible_vacancies(student), pk=vacancy_id)
    questions = list(vacancy.questions.all())
    conditions = [{"code": c, "label": condition_label(c)} for c in (vacancy.conditions or [])]
    errors = []
    if request.method == "POST":
        cond_answers = {}
        for c in conditions:
            value = request.POST.get(f"cond_{c['code']}")
            if value not in ("1", "0"):
                errors.append(f"«{c['label']}»: tanlang.")
            cond_answers[c["code"]] = value == "1"
        answers = {}
        for q in questions:
            text = (request.POST.get(f"q_{q.pk}") or "").strip()
            if not ANSWER_MIN_CHARS <= len(text) <= ANSWER_MAX_CHARS:
                errors.append(f"Javob {ANSWER_MIN_CHARS}–{ANSWER_MAX_CHARS} belgi bo'lishi kerak.")
            answers[q.pk] = text
        if not errors:
            scored = {q.pk: score_answer(q.text, q.rubric, answers[q.pk], request=request) for q in questions}
            with transaction.atomic():
                Application.objects.filter(student=student, vacancy=vacancy).delete()
                application = Application.objects.create(student=student, vacancy=vacancy, conditions=cond_answers)
                scores = []
                for q in questions:
                    result = scored[q.pk]
                    VacancyAnswer.objects.create(
                        application=application, question=q, answer=answers[q.pk],
                        score=result["score"] if result else None, comment=result["comment"] if result else "",
                    )
                    if result:
                        scores.append(result["score"])
                if questions and len(scores) == len(questions):
                    application.question_score = sum(scores) * TRUST_MAX / (len(scores) * ANSWER_MAX)
                    application.save(update_fields=["question_score"])
            messages.success(request, "Ariza yuborildi.")
            return redirect("tjobs:student_jobs")
    return render(request, "jobs/apply.html", {
        "student": student, "vacancy": vacancy, "questions": questions, "conditions": conditions,
        "errors": errors, "min_chars": ANSWER_MIN_CHARS, "max_chars": ANSWER_MAX_CHARS, "seconds": ANSWER_SECONDS,
        "post": request.POST if request.method == "POST" else {},
    })
