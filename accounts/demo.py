"""Demo holatini seed/demo.json dagi ko'rinishga qaytaradi.

Faqat is_demo=True talaba va korxonalarga tegadi. Haqiqiy foydalanuvchilar natijasi o'zgarmaydi.
Jurnal (AuditLog) o'chirilmaydi.
"""

from django.db import transaction
from django.utils import timezone

from feedback.models import Feedback
from integrations.demo import demo_data
from jobs.models import Application, Vacancy, VacancyAnswer, VacancyQuestion, VacancyRequirement
from learning.models import LearningPlan
from proctoring.models import AuditLog, ProctorSession
from skills.models import Skill, SkillResult, TestAttempt
from skills.seed import load_questions, parse_level

from .models import Employer, Student


@transaction.atomic
def reset_demo():
    """Natija: savol banki bo'yicha ogohlantirishlar ro'yxati."""
    data = demo_data()
    warnings = load_questions()
    skills = {s.code: s for s in Skill.objects.all()}

    # Talabalar: ro'yxatdagilar qoladi (id o'zgarmaydi), boshqa demo talabalar o'chiriladi.
    keep_ids = []
    for row in data["students"]:
        student, _ = Student.objects.update_or_create(
            external_id=row["external_id"],
            defaults={
                "full_name": row["full_name"],
                "region": row.get("region", ""),
                "graduation_year": row.get("graduation_year"),
                "is_demo": True,
            },
        )
        keep_ids.append(student.pk)
    demo_students = Student.objects.filter(is_demo=True)
    for model in (Feedback, LearningPlan, Application, SkillResult, TestAttempt):
        model.objects.filter(student__in=demo_students).delete()
    demo_students.exclude(pk__in=keep_ids).delete()

    students = {s.external_id: s for s in Student.objects.filter(pk__in=keep_ids)}
    SkillResult.objects.bulk_create(
        [
            SkillResult(
                student=students[row["student"]],
                skill=skills[row["skill"]],
                level=parse_level(row["level"]),
                trust=row["trust"],
                is_proctored=row.get("proctored", False),
            )
            for row in data["skill_results"]
        ]
    )

    # Korxonalar: demo korxonalarning barcha vakansiyalari o'chadi, ro'yxatdagilari qayta yoziladi.
    keep_stirs = [row["stir"] for row in data["employers"]]
    Vacancy.objects.filter(employer__is_demo=True).delete()
    Employer.objects.filter(is_demo=True).exclude(stir__in=keep_stirs).delete()
    employers = {}
    for row in data["employers"]:
        employer, _ = Employer.objects.update_or_create(
            stir=row["stir"], defaults={"name": row["name"], "region": row.get("region", ""), "is_demo": True}
        )
        employers[row["stir"]] = employer

    for row in data["vacancies"]:
        vacancy = Vacancy.objects.create(
            employer=employers[row["employer"]],
            title=row["title"],
            region=row.get("region", ""),
            city=row.get("city", ""),
            is_remote=row.get("is_remote", False),
            salary=row.get("salary"),
            conditions=row.get("conditions", []),
        )
        VacancyRequirement.objects.bulk_create(
            [
                VacancyRequirement(vacancy=vacancy, skill=skills[code], min_level=parse_level(level))
                for code, level in row["requirements"].items()
            ]
        )
        questions = [
            VacancyQuestion.objects.create(vacancy=vacancy, text=q["text"], rubric=q["rubric"], order=i)
            for i, q in enumerate(row.get("questions", []), start=1)
        ]
        for app_row in row.get("applications", []):
            student = Student.objects.get(external_id=app_row["student"])
            application = Application.objects.create(student=student, vacancy=vacancy, conditions=app_row.get("conditions", {}))
            scores = []
            for question, ans in zip(questions, app_row["answers"]):
                VacancyAnswer.objects.create(
                    application=application, question=question, answer=ans["answer"],
                    score=ans.get("score"), comment=ans.get("comment", ""), met=ans.get("met", []),
                )
                if ans.get("score") is not None:
                    scores.append(ans["score"])
            if scores:
                application.question_score = sum(scores) * 100 / (len(scores) * 5)
                application.save(update_fields=["question_score"])

    # Demo nazoratchilarning ochiq seanslari yopiladi: keyingi hakam toza ekran ko'radi. Jurnal qoladi.
    demo_proctors = [row["external_id"] for row in data["proctors"]]
    for session in ProctorSession.objects.filter(proctor__external_id__in=demo_proctors, closed_at__isnull=True):
        session.closed_at = timezone.now()
        session.save(update_fields=["closed_at"])
        AuditLog.record("tizim", "seans yopildi (demo qayta tiklandi)", f"seans #{session.pk}")

    AuditLog.record("tizim", "demo qayta tiklandi")
    return warnings
