from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_POST

from ai import client as ai_client
from ai import interview as ai_interview

from accounts import pricing
from accounts.session import role_required
from proctoring import services as proctoring
from proctoring.models import AuditLog

from . import retest, scoring, services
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
            # TZ «To'lov»: 1-test bepul, keyingisi pullik. MVP'da pul yechilmaydi, «Pullik (demo)» oynasi tasdiqlanadi.
            demo_paid = request.POST.get("demo_paid") == "1"
            if retest.gate(student, skill).is_paid and not demo_paid:
                return redirect(reverse("skills:test", args=[skill.code]) + "?pullik=1")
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
                retest.start_attempt(student, skill, session=session, demo_paid=demo_paid)
            except retest.PaymentRequired:
                return redirect(reverse("skills:test", args=[skill.code]) + "?pullik=1")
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
                return finish_test(request, attempt)
        return redirect("skills:test", skill_code=skill.code)

    if attempt is None:
        last = student.attempts.filter(skill=skill).exclude(status=TestAttempt.STATUS_TEST).first()
        return render(
            request,
            "skills/test_start.html",
            {"skill": skill, "missing": bank_missing(skill), "last": last, "plan": scoring.LEVEL_PLAN,
             "total": scoring.QUESTIONS_PER_TEST, "max_points": scoring.MAX_POINTS,
             "gate": retest.gate(student, skill), "show_paid": request.GET.get("pullik") == "1",
             "test_price": pricing.price_label("student_test")},
        )

    item = services.current_item(attempt)
    if item is None:
        return finish_test(request, attempt)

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


def finish_test(request, attempt):
    """AI yoqilgan bo'lsa suhbatga o'tadi, aks holda darhol natija."""
    if ai_client.is_enabled():
        services.start_interview(attempt, request=request)
        return redirect("skills:interview", attempt_id=attempt.pk)
    services.finalize(attempt)
    return redirect("skills:result", attempt_id=attempt.pk)


@role_required("student")
def interview(request, student, attempt_id):
    """AI suhbat chat ko'rinishida. JS bo'lsa javob interview_answer orqali ketadi, bo'lmasa shu forma POST qiladi."""
    # Faqat o'z urinishi: boshqa talaba uchun 404.
    attempt = get_object_or_404(TestAttempt.objects.select_related("skill"), pk=attempt_id, student=student)
    if attempt.status != TestAttempt.STATUS_INTERVIEW:
        return redirect("skills:result", attempt_id=attempt.pk)
    turn = services.current_turn(attempt)
    if turn is not None and request.method == "POST" and request.POST.get("order") == str(turn.order):
        services.answer_turn(
            turn, request.POST.get("answer", ""), request=request, timed_out=request.POST.get("timeout") == "1"
        )
        return redirect("skills:interview", attempt_id=attempt.pk)
    if turn is None:
        services.finish_interview(attempt)
        return redirect("skills:result", attempt_id=attempt.pk)
    turns = list(attempt.interview.all())
    return render(
        request,
        "skills/interview.html",
        {"attempt": attempt, "skill": attempt.skill, "turn": services.turn_data(turn), "total": len(turns),
         "history": [services.turn_data(t) for t in turns if t.order < turn.order],
         "remaining": services.turn_remaining(turn), "seconds": ai_interview.SECONDS_PER_QUESTION,
         "min_chars": ai_interview.MIN_CHARS, "max_chars": ai_interview.MAX_CHARS},
    )


@require_POST
@role_required("student")
def interview_answer(request, student, attempt_id):
    """Chat uchun JSON: javobni oladi, bahosini va keyingi savolni yoki suhbat yakunini qaytaradi.

    Qoidalar forma bilan bir xil: tartib tekshiruvi, server vaqti, 30–300 belgi, ballni kod yig'adi.
    """
    attempt = get_object_or_404(TestAttempt.objects.select_related("skill"), pk=attempt_id, student=student)
    result_url = reverse("skills:result", kwargs={"attempt_id": attempt.pk})
    if attempt.status != TestAttempt.STATUS_INTERVIEW:
        return JsonResponse(
            {"ok": False, "error": "finished", "message": "Suhbat allaqachon tugagan.", "result_url": result_url},
            status=409,
        )
    turn = services.current_turn(attempt)
    if turn is None or request.POST.get("order") != str(turn.order):
        # Eski sahifadan yoki ikkinchi marta yuborilgan javob hisobga olinmaydi.
        return JsonResponse(
            {"ok": False, "error": "stale", "message": "Bu savolga javob allaqachon qabul qilingan.", "reload": True},
            status=409,
        )
    turn = services.answer_turn(
        turn, request.POST.get("answer", ""), request=request, timed_out=request.POST.get("timeout") == "1"
    )
    data = {"ok": True, "turn": services.turn_data(turn), "next": None, "outcome": None, "result_url": result_url}
    # Talaba javobi pufakchasini JS darhol chizadi, server faqat baho pufakchasini qaytaradi.
    data["score_html"] = render_to_string("skills/_interview_score.html", {"t": data["turn"]}, request=request)
    following = services.current_turn(attempt)
    if following is not None:
        data["next"] = {**services.turn_data(following), "remaining": services.turn_remaining(following)}
        data["next_html"] = render_to_string("skills/_interview_question.html", {"t": data["next"]}, request=request)
    else:
        attempt = services.finish_interview(attempt)
        data["outcome"] = services.interview_outcome(attempt)
        data["outcome_html"] = render_to_string(
            "skills/_interview_outcome.html", {"o": data["outcome"], "result_url": result_url}, request=request
        )
    return JsonResponse(data)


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
    if attempt.status == TestAttempt.STATUS_INTERVIEW:
        return redirect("skills:interview", attempt_id=attempt.pk)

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
            "interview": services.interview_outcome(attempt),
        },
    )
