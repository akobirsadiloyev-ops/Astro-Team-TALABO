"""«Yo'l ko'rsatuvchi» kartasi: {% load guide %}{% guide_card student %}. Son bazadan sanaladi."""

from django import template

from jobs.analysis import PASS_PERCENT
from jobs.analysis import guide as compute_guide

register = template.Library()


@register.inclusion_tag("jobs/_guide_card.html")
def guide_card(student):
    return {"g": compute_guide(student), "pass_percent": PASS_PERCENT}
