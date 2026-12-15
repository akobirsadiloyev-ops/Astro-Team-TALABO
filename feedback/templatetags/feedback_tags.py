from django import template

from feedback.forms import COMMENT_MAX, RATING_CHOICES
from feedback.models import Feedback

register = template.Library()


@register.inclusion_tag("feedback/_box.html", takes_context=True)
def feedback_box(context, attempt):
    """Natija sahifasidagi fikr bloki. View'ni o'zgartirmaslik uchun tag o'zi so'raydi."""
    student = context.get("current_student")
    given = None
    if student is not None and attempt is not None:
        given = Feedback.objects.filter(student=student, attempt=attempt).first()
    return {
        "attempt": attempt,
        "given": given,
        "ratings": [value for value, _ in RATING_CHOICES],
        "comment_max": COMMENT_MAX,
        "csrf_token": context.get("csrf_token"),
    }
