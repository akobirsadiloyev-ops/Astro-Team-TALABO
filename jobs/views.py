from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.shortcuts import get_object_or_404, redirect, render

from accounts.session import role_required
from proctoring.models import AuditLog
from skills.models import Skill

from ai import summary as ai_summary
from ai.client import is_enabled as ai_enabled
from ai.vacancy import extract_vacancy

from .forms import CONDITIONS, MAX_QUESTIONS, MAX_REQUIREMENTS, VacancyForm, parse_questions, parse_requirements
from .matching import rank_candidates
from .models import Vacancy, VacancyQuestion, VacancyRequirement


def actor(employer):
    return f"ish beruvchi #{employer.pk} {employer}"


@role_required("employer")
def vacancy_new(request, employer):
    requirement_errors = []
    question_errors = []
    chosen = []
    questions = []
    conditions = []
    raw_text = ""
    if request.method == "POST":
        form = VacancyForm(request.POST)
        requirements, requirement_errors = parse_requirements(request.POST)
        questions, question_errors = parse_questions(request.POST)
        conditions = [c for c in request.POST.getlist("conditions") if c in dict(CONDITIONS)]
        raw_text = request.POST.get("raw_text", "").strip()[:3000]
        chosen = [(s.code, level) for s, level in requirements]
        if form.is_valid() and not requirement_errors and not question_errors:
            with transaction.atomic():
                vacancy = form.save(commit=False)
                vacancy.employer = employer
                vacancy.conditions = conditions
                vacancy.raw_text = raw_text
                vacancy.save()
                VacancyRequirement.objects.bulk_create(
                    [VacancyRequirement(vacancy=vacancy, skill=skill, min_level=level) for skill, level in requirements]
                )
                VacancyQuestion.objects.bulk_create(
                    [
                        VacancyQuestion(vacancy=vacancy, text=text, rubric=rubric, order=i)
                        for i, (text, rubric) in enumerate(questions, start=1)
                    ]
                )
                AuditLog.record(actor(employer), "vakansiya joylandi", f"#{vacancy.pk} {vacancy.title}")
            return redirect("jobs:candidates", vacancy_id=vacancy.pk)
    else:
        form = VacancyForm(initial={"region": employer.region or "Buxoro viloyati"})

    rows = chosen + [("", None)] * (MAX_REQUIREMENTS - len(chosen))
    question_rows = questions + [("", "")] * (MAX_QUESTIONS - len(questions))
    return render(
        request,
        "jobs/vacancy_new.html",
        {
            "employer": employer,
            "form": form,
            "skills": Skill.objects.order_by("-is_active", "name"),
            "rows": rows,
            "requirement_errors": requirement_errors,
            "question_rows": question_rows,
            "question_errors": question_errors,
            "condition_choices": CONDITIONS,
            "conditions": conditions,
            "raw_text": raw_text,
            "vacancies": employer.vacancies.prefetch_related("requirements__skill"),
        },
    )


AI_OFF = "AI ulanmagan: formani o'zingiz to'ldiring."
AI_FAILED = "AI hozir javob bermadi. Formani o'zingiz to'ldiring."
AI_EMPTY = "Avval vakansiyani yozing yoki ayting."


@require_POST
@role_required("employer")
def vacancy_ai(request, employer):
    """Erkin matn (yoki ovoz) → forma maydonlari. Inson keyin tekshiradi va joylaydi.

    Kalit yo'q yoki AI javob bermasa ochiq aytiladi, forma soxta ma'lumot bilan to'ldirilmaydi.
    """
    text = request.POST.get("raw_text", "").strip()
    if not text:
        return JsonResponse({"ok": False, "reason": "empty", "message": AI_EMPTY})
    if not ai_enabled():
        return JsonResponse({"ok": False, "reason": "off", "message": AI_OFF})
    try:
        data = extract_vacancy(text, request=request)
    except Exception:  # noqa: BLE001 — bu endpoint hech qachon 500 qaytarmaydi
        data = None
    if data is None:
        return JsonResponse({"ok": False, "reason": "failed", "message": AI_FAILED})
    return JsonResponse({"ok": True, **data})


@role_required("employer")
def candidates(request, employer, vacancy_id):
    # Faqat o'z vakansiyasi: boshqa korxonaniki 404.
    vacancy = get_object_or_404(Vacancy.objects.select_related("employer"), pk=vacancy_id, employer=employer)
    proctored_only = request.GET.get("otm") == "1"
    return render(
        request,
        "jobs/candidates.html",
        {
            "employer": employer,
            "vacancy": vacancy,
            "requirements": vacancy.requirements.select_related("skill"),
            "matches": ai_summary.attach_interviews(rank_candidates(vacancy, proctored_only=proctored_only)),
            "proctored_only": proctored_only,
            "vacancies": employer.vacancies.all(),
        },
    )


@require_POST
@role_required("employer")
def candidates_ai_summary(request, employer, vacancy_id):
    """Reytingga AI xulosasi (JSON). Faqat vakansiya egasi; tartib va foizni AI o'zgartirmaydi."""
    vacancy = get_object_or_404(Vacancy.objects.select_related("employer"), pk=vacancy_id, employer=employer)
    matches = rank_candidates(vacancy, proctored_only=request.POST.get("otm") == "1")
    try:
        data = ai_summary.ranking_summary(vacancy, matches, request=request)
    except Exception:  # noqa: BLE001 — bu endpoint hech qachon 500 qaytarmaydi
        data = {"ok": False, "state": "failed", "message": ai_summary.AI_FAILED, "retry": True}
    return JsonResponse(data)
