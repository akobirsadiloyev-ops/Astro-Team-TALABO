from django.core.management.base import BaseCommand

from skills.models import Skill
from skills.seed import bank_counts, load_questions


class Command(BaseCommand):
    help = "seed/questions_*.json fayllarini savol bankiga yuklaydi."

    def handle(self, *args, **options):
        warnings = load_questions()
        for skill in Skill.objects.filter(is_active=True):
            counts = ", ".join(f"{skill.level_label(level)}: {n}" for level, n in bank_counts(skill).items())
            self.stdout.write(f"{skill.name}: {counts}")
        for warning in warnings:
            self.stderr.write(self.style.WARNING(warning))
