"""Chop etiladigan rezyume: faqat tizimdagi ma'lumot, hech narsa qo'shib yozilmaydi.

Daraja, ishonch balli va «OTM nazoratida» belgisi SkillResult dan olinadi (ularni kod hisoblagan).
Darajasi berilmagan natija rezyumega kirmaydi. Aloqa ma'lumoti (telefon, PIN) chiqmaydi.
"""


def resume_context(student):
    results = student.skill_results.filter(level__isnull=False).select_related("skill", "attempt").order_by("skill__name")
    skills = []
    for r in results:
        finished = r.attempt.finished_at if r.attempt_id and r.attempt.finished_at else None
        skills.append(
            {
                "name": r.skill.name,
                "level": r.level_label,
                "trust": r.trust,
                "proctored": r.is_proctored,
                # Demo natijada urinish yo'q: tizimga yozilgan sana ko'rsatiladi.
                "date": finished or r.updated_at,
            }
        )
    return {"person": student, "skills": skills}
