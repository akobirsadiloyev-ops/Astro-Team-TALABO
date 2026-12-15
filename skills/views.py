from django.contrib import messages
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.session import role_required
from proctoring import services as proctoring
from proctoring.models import AuditLog

from . import scoring, services
from .models import Skill, TestAttempt
from .seed import bank_missing


def get_skill(code):
    return get_object_or_404(Skill, code=code, is_active=True)


@role_required("student")
def test(request, student, skill_code):
    skill = get_skill(skill_code)
    attempt = services.active_attempt(student, skill)

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "start" and attempt is None:
            session = None
            code = request.POST.get("session_code", "").strip()
            if code:
                try:
                    session = proctoring.verify_code(code, proctoring.client_ip(request))
                except proctoring.CodeRejected as exc:
                    AuditLog.record(services.actor(student), "seans kodi rad etildi", exc.message)
                    messages.error(request, exc.message)
                    return redirect("skills:test", skill_code=skill.code)
            try:
                services.start_attempt(student, skill, session=session)
            except services.BankIncomplete:
                messages.error(request, f"{skill.name} savol banki hali to'liq emas.")
            return redirect("skills:test", skill_code=skill.code)
        if action == "next" and attempt is not None:
            item = services.current_item(attempt)
            # Eski sahifadan yuborilgan javob (orqaga qaytish yoki ikki marta bosish) hisobga olinmaydi.
            if item is not None and request.POST.get("order") == str(item.order):
                answer = services.parse_answer(item.question, request.POST)
                services.submit_answer(item, answer, timed_out=request.POST.get("timeout") == "1")
            if not attempt.items.filter(answered_at__isnull=True).exists():
                services.finalize(attempt)
                return redirect("skills:result", attempt_id=attempt.pk)
        return redirect("skills:test", skill_code=skill.code)

    if attempt is None:
        last = student.attempts.filter(skill=skill).exclude(status=TestAttempt.STATUS_TEST).first()
        return render(
            request,
            "skills/test_start.html",
            {"skill": skill, "missing": bank_missing(skill), "last": last, "plan": scoring.LEVEL_PLAN,
             "total": scoring.QUESTIONS_PER_TEST, "max_points": scoring.MAX_POINTS},
        )

    item = services.current_item(attempt)
    if item is None:
        services.finalize(attempt)
        return redirect("skills:result", attempt_id=attempt.pk)

    question = item.question
    return render(
        request,
        "skills/test_question.html",
        {
            "skill": skill,
            "attempt": attempt,
            "item": item,
            "question": question,
            "public": services.public_data(question),
            "remaining": services.remaining_seconds(item),
            "total": scoring.QUESTIONS_PER_TEST,
            "max_tab_exits": scoring.MAX_TAB_EXITS,
            "template_name": f"skills/q_{question.type}.html",
        },
    )


@require_POST
@role_required("student")
def tab_exit(request, student, skill_code):
    skill = get_skill(skill_code)
    attempt = services.active_attempt(student, skill)
    if attempt is None:
        return JsonResponse({"status": "none"})
    attempt = services.register_tab_exit(attempt)
    return JsonResponse(
        {
            "status": attempt.status,
            "tab_exits": attempt.tab_exits,
            "max": scoring.MAX_TAB_EXITS,
            "result_url": reverse("skills:result", kwargs={"attempt_id": attempt.pk}),
        }
    )


@role_required("student")
def result(request, student, attempt_id):
    # Faqat o'z urinishi: boshqa talabaning natijasi 404.
    attempt = get_object_or_404(TestAttempt.objects.select_related("skill", "session"), pk=attempt_id, student=student)
    if attempt.status == TestAttempt.STATUS_TEST:
        return redirect("skills:test", skill_code=attempt.skill.code)

    by_level = []
    items = list(attempt.items.select_related("question"))
    for level, count in scoring.LEVEL_PLAN.items():
        level_items = [i for i in items if i.question.level == level]
        by_level.append(
            {
                "label": attempt.skill.level_label(level),
                "count": len(level_items),
                "got": scoring.total_points((level, i.score) for i in level_items),
                "max": len(level_items) * scoring.POINTS_BY_LEVEL[level],
            }
        )
    thresholds = [
        {"label": attempt.skill.level_label(level), "from": low, "to": high}
        for (low, level), high in zip(reversed(scoring.LEVEL_THRESHOLDS), [7, 13, 20, scoring.MAX_POINTS])
    ]
    return render(
        request,
        "skills/result.html",
        {
            "attempt": attempt,
            "skill": attempt.skill,
            "by_level": by_level,
            "thresholds": thresholds,
            "trust": scoring.trust_parts(attempt.interview_score, attempt.tab_exits, attempt.session_id is not None),
            "max_points": scoring.MAX_POINTS,
        },
    )
