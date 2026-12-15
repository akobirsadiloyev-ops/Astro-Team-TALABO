"""«Taklif» shablon teglari. Ko'rinishlarga tegmasdan, bitta {% include %} bilan ulanadi."""

from django import template
from django.db.models import Case, IntegerField, Value, When
from django.templatetags.static import static
from django.utils.html import format_html

from jobs.offers import Offer

register = template.Library()


@register.simple_tag
def offer_for(vacancy, student):
    """Shu vakansiyada shu talabaga yuborilgan taklif yoki None. Vakansiya bo'yicha bitta so'rov."""
    cache = getattr(vacancy, "_offers_by_student", None)
    if cache is None:
        cache = {o.student_id: o for o in Offer.objects.filter(vacancy=vacancy)}
        vacancy._offers_by_student = cache
    return cache.get(student.pk)


@register.simple_tag
def student_offers(student):
    """Talabaning takliflari: javob kutilayotganlari tepada, keyin yangilari."""
    return list(
        Offer.objects.filter(student=student)
        .select_related("vacancy__employer")
        .annotate(open_first=Case(When(status=Offer.STATUS_SENT, then=Value(0)), default=Value(1), output_field=IntegerField()))
        .order_by("open_first", "-created_at")
    )


@register.simple_tag(takes_context=True)
def offer_script(context):
    """offers.js sahifaga bir marta qo'shiladi, nomzod nechta bo'lsa ham."""
    request = context.get("request")
    if request is not None:
        if getattr(request, "_offer_script_done", False):
            return ""
        request._offer_script_done = True
    return format_html('<script src="{}" defer></script>', static("js/offers.js"))
