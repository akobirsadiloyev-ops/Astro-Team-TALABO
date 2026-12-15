"""Profil va natija sahifasiga o'quv reja bloklari. View'larni o'zgartirmaslik uchun inclusion tag."""

from django import template
from django.db.models import Count, Q

from learning.models import LearningPlan

register = template.Library()

PROFILE_PLANS = 5


@register.inclusion_tag("learning/_profile_plans.html", takes_context=True)
def learning_plans(context):
    """Talabaning oxirgi rejalari: nechta dars tugagani, sertifikat va bepul qayta test."""
    student = context.get("current_student")
    plans = []
    if student is not None:
        qs = (
            LearningPlan.objects.filter(student=student)
            .select_related("skill")
            .annotate(total=Count("progress"), done=Count("progress", filter=Q(progress__completed_at__isnull=False)))
        )
        for plan in qs[:PROFILE_PLANS]:
            cert = plan.progress.exclude(certificate_id="").first()
            retest_open = bool(cert and cert.retest_used_at is None and plan.skill.is_active)
            plans.append({"plan": plan, "certificate": cert, "retest_open": retest_open})
    return {"plans": plans}


@register.inclusion_tag("learning/_next_level.html")
def learning_next(attempt):
    """Natija sahifasida: bepul qayta test holati va keyingi daraja uchun o'quv reja."""
    from skills import retest

    skill = attempt.skill
    level = attempt.level or 0
    finished = attempt.status == attempt.STATUS_FINISHED
    data = {
        "skill": skill,
        "was_free": retest.was_free_retest(attempt),
        "free_open": skill.is_active and retest.free_retest(attempt.student, skill) is not None,
        "show": finished and level < 4,
    }
    if data["show"]:
        data.update(to=level + 1, to_label=skill.level_label(level + 1))
    return data
