"""Profil va natija sahifasiga o'quv reja bloklari. View'larni o'zgartirmaslik uchun inclusion tag."""

from django import template
from django.db.models import Count, Q

from learning.models import LearningPlan

register = template.Library()

PROFILE_PLANS = 5


@register.inclusion_tag("learning/_profile_plans.html", takes_context=True)
def learning_plans(context):
    """Talabaning oxirgi rejalari: nechta dars tugagani va sertifikat."""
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
            plans.append({"plan": plan, "certificate": cert})
    return {"plans": plans}


@register.inclusion_tag("learning/_next_level.html")
def learning_next(attempt):
    """Natija sahifasida: keyingi daraja uchun o'quv reja. Eng yuqori darajada ko'rinmaydi."""
    level = attempt.level or 0
    if attempt.status != attempt.STATUS_FINISHED or level >= 4:
        return {"show": False}
    skill = attempt.skill
    return {"show": True, "skill": skill, "to": level + 1, "to_label": skill.level_label(level + 1)}
