"""Profil uchun: qaysi ko'nikmada bepul qayta test ochilgan. View'ni o'zgartirmaslik uchun tag.

{% load retest %}{% free_retest_skills student as free_ids %} ... {% if t.skill.pk in free_ids %}
"""

from django import template

from skills.access import free_retest_skill_ids

register = template.Library()


@register.simple_tag
def free_retest_skills(student):
    return free_retest_skill_ids(student) if student is not None else set()
