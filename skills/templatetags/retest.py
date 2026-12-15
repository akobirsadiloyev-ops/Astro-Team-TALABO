"""«Bepul qayta test ochildi» belgisi. Yagona manba: skills.access (unused_lessons). View'ni o'zgartirmaslik uchun tag.

{% load retest %}{% free_retest_skills student as free_ids %} ... {% if t.skill.pk in free_ids %}
{% load retest %}{% free_retest_badge student skill %}  ← profil, natija, dars va sertifikat sahifalari shuni ishlatadi
"""

from django import template

from skills.access import free_retest_skill_ids

register = template.Library()


@register.simple_tag
def free_retest_skills(student):
    return free_retest_skill_ids(student) if student is not None else set()


@register.inclusion_tag("skills/_free_retest_badge.html")
def free_retest_badge(student, skill, link=False, free_ids=None):
    """Shu ko'nikmada ishlatilmagan bepul qayta test bo'lsa belgi. link=True: test sahifasiga havola."""
    if free_ids is None:
        free_ids = free_retest_skill_ids(student) if student is not None else set()
    return {"show": skill.is_active and skill.pk in free_ids, "skill": skill, "link": link}
