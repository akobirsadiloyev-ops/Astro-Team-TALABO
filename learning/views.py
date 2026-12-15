from django.contrib import messages
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.session import current, role_required
from jobs.models import Vacancy
from skills.models import Skill

from . import content, services
from .models import LearningPlan, LessonProgress

RESULT_KEY = "lesson_result_{}"


def wants_json(request):
    return request.POST.get("format") == "json"


def visible_vacancy(student, raw_id):
    """Talaba ko'ra oladigan faol vakansiya yoki None. Boshqa id jimgina e'tiborsiz qoladi."""
    if not str(raw_id or "").isdigit():
        return None
    return Vacancy.objects.filter(
        pk=int(raw_id), status=Vacancy.STATUS_ACTIVE, employer__is_demo=student.is_demo
    ).first()


@role_required("student")
def plan_new(request, student):
    """/t/reja/yangi/?skill=<kod>&to=<daraja>&vakansiya=<id>: tasdiqlash sahifasi, reja POST bilan tuziladi."""
    params = request.POST if request.method == "POST" else request.GET
    skill = get_object_or_404(Skill, code=params.get("skill", ""))
    vacancy = visible_vacancy(student, params.get("vakansiya"))
    from_level = services.current_level(student, skill)
    to_level = services.target_level(student, skill, params.get("to"), vacancy)
    enough = from_level is not None and from_level >= to_level

    if request.method == "POST":
        if enough:
            message = f"{skill.name} bo'yicha darajangiz yetarli, reja kerak emas."
            if wants_json(request):
                return JsonResponse({"ok": False, "message": message})
            messages.error(request, message)
            return redirect("accounts:student_profile")
        plan, reason = services.create_plan(student, skill, to_level, vacancy=vacancy, request=request)
        note = f"{reason}: tayyor shablon reja berildi." if reason else ""
        if note:
            messages.error(request, note)
        url = reverse("learning:plan", args=[plan.pk])
        if wants_json(request):
            return JsonResponse({"ok": True, "url": url, "source": plan.source, "message": note})
        return redirect(url)

    return render(request, "learning/plan_new.html", {
        "student": student,
        "skill": skill,
        "vacancy": vacancy,
        "from_label": skill.level_label(from_level) if from_level else "daraja yo'q",
        "to_label": skill.level_label(to_level),
        "to_level": to_level,
        "enough": enough,
        "wrong_count": len(services.wrong_topics(student, skill)),
        "existing": LearningPlan.objects.filter(student=student, skill=skill).first(),
    })


@role_required("student")
def plan(request, student, plan_id):
    # Faqat o'z rejasi: boshqa talabaniki 404.
    plan = get_object_or_404(LearningPlan.objects.select_related("skill", "vacancy"), pk=plan_id, student=student)
    rows = {p.lesson: p for p in plan.progress.all()}
    weeks = []
    for week in plan.weeks:
        lessons = []
        for lesson in week["lessons"]:
            row = rows.get(lesson["id"])
            if row is None:
                continue
            lessons.append({"id": lesson["id"], "title": lesson["title"], "row": row, "state": services.lesson_state(row),
                            "mini": content.is_mini_lesson(lesson["id"])})
        weeks.append({"week": week["week"], "topic": week["topic"], "lessons": lessons})
    # Shu maqsad daraja uchun sertifikat bitta: oldingi rejada berilgan bo'lsa ham shu ko'rsatiladi.
    certificate = services.target_certificate(plan)
    return render(request, "learning/plan.html", {
        "student": student, "plan": plan, "weeks": weeks, "certificate": certificate,
        "done": sum(1 for r in rows.values() if r.completed_at), "total": len(rows),
    })


def own_lesson(student, lesson_id):
    return get_object_or_404(
        LessonProgress.objects.select_related("plan__skill", "plan__student"), pk=lesson_id, plan__student=student
    )


@role_required("student")
def lesson(request, student, lesson_id):
    progress = own_lesson(student, lesson_id)
    key = RESULT_KEY.format(progress.pk)
    if request.method == "POST":
        if not services.has_content(progress):
            return redirect("learning:lesson", lesson_id=progress.pk)
        answers = services.read_answers(progress, request.POST)
        result = services.submit(progress, answers)
        # Natija bir marta ko'rsatiladi, javoblar formada qoladi. To'g'ri javob saqlanmaydi.
        request.session[key] = {**result, "answers": [a if a is not None else "" for a in answers]}
        return redirect(reverse("learning:lesson", args=[progress.pk]) + "#natija")

    result = request.session.pop(key, None)
    answers = result["answers"] if result else []
    questions = services.exercise(progress) if services.has_content(progress) else []
    for number, q in enumerate(questions, start=1):
        q["number"] = number
        q["value"] = str(answers[number - 1]) if number <= len(answers) else ""
    return render(request, "learning/lesson.html", {
        "student": student,
        "progress": progress,
        "plan": progress.plan,
        "info": services.lesson_info(progress),
        "state": services.lesson_state(progress),
        "mini": services.is_mini(progress),
        "paragraphs": content.MINI_LESSON_TEXT if services.is_mini(progress) else [],
        "columns": content.SALES_COLUMNS,
        "rows": content.SALES_ROWS,
        "questions": questions,
        "result": result,
        "pass_percent": content.PASS_PERCENT,
        "next_row": next_row(progress),
        "target_cert": services.target_certificate(progress.plan) if services.is_mini(progress) else None,
    })


def next_row(progress):
    nxt = services.lesson_info(progress)["next"]
    return progress.plan.progress.filter(lesson=nxt).first() if nxt else None


@require_POST
@role_required("student")
def lesson_generate(request, student, lesson_id):
    """AI darsni yaratadi (15 soniyagacha). Javob doim JSON, 500 qaytmaydi."""
    progress = own_lesson(student, lesson_id)
    try:
        outcome = services.generate_lesson(progress, request=request)
    except Exception:  # noqa: BLE001 — bu endpoint hech qachon 500 qaytarmaydi
        outcome = services.AI_FAILED
    if outcome is True:
        return JsonResponse({"ok": True})
    return JsonResponse({"ok": False, "message": f"{outcome}: dars hali tayyor emas. Keyinroq urinib ko'ring."})


def certificate(request, cert_id):
    """Ochiq tekshirish sahifasi: ID ni taxmin qilib bo'lmaydi. Qayta test tugmasi faqat egasiga ko'rinadi."""
    if not cert_id:
        raise Http404
    progress = get_object_or_404(
        LessonProgress.objects.select_related("plan__student", "plan__skill"),
        certificate_id=cert_id, completed_at__isnull=False,
    )
    plan = progress.plan
    viewer = current(request, "student")
    return render(request, "learning/certificate.html", {
        "progress": progress,
        "plan": plan,
        "module": services.module_name(progress),
        "is_owner": viewer is not None and viewer.pk == plan.student_id,
    })
