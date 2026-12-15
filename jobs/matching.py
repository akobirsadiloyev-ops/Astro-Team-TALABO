"""Moslik foizi. Kod hisoblaydi, AI emas.

M = 60 · B/n + 30 · Ī/100 + 10J

n: talab qilingan ko'nikmalar soni, B: darajasi yetganlari, Ī: shu ko'nikmalar bo'yicha
o'rtacha ishonch balli (yo'q ko'nikma 0), J: viloyat mos yoki ish masofaviy bo'lsa 1.
Yaxlitlash oddiy: 0,5 yuqoriga. Jins, yosh va rasm hisobga kirmaydi.
"""

import math
from dataclasses import dataclass, field
from fractions import Fraction

from skills.models import SkillResult

SKILLS_WEIGHT = 60    # talab qilingan ko'nikmalardan nechtasi yetgani
TRUST_WEIGHT = 30     # o'rtacha ishonch balli
REGION_WEIGHT = 10    # viloyat mos yoki ish masofaviy
TRUST_MAX = 100


@dataclass
class SkillRow:
    skill: object
    required: int
    result: object = None

    @property
    def level(self):
        return self.result.level if self.result else None

    @property
    def trust(self):
        return self.result.trust if self.result else 0

    @property
    def proctored(self):
        return bool(self.result and self.result.is_proctored)

    @property
    def ok(self):
        return self.level is not None and self.level >= self.required

    @property
    def interview_skipped(self):
        attempt = self.result.attempt if self.result else None
        return attempt is not None and attempt.interview_score is None

    @property
    def level_label(self):
        return self.skill.level_label(self.level) if self.level else "yo'q"

    @property
    def required_label(self):
        return self.skill.level_label(self.required)


@dataclass
class Match:
    student: object
    rows: list = field(default_factory=list)
    region_ok: bool = False
    is_remote: bool = False

    @property
    def n(self):
        return len(self.rows)

    @property
    def met(self):
        return sum(1 for r in self.rows if r.ok)

    @property
    def avg_trust(self):
        return Fraction(sum(r.trust for r in self.rows), self.n) if self.n else Fraction(0)

    @property
    def j(self):
        return 1 if self.is_remote or self.region_ok else 0

    @property
    def skills_part(self):
        return Fraction(SKILLS_WEIGHT * self.met, self.n) if self.n else Fraction(0)

    @property
    def trust_part(self):
        return TRUST_WEIGHT * self.avg_trust / TRUST_MAX

    @property
    def region_part(self):
        return REGION_WEIGHT * self.j

    @property
    def raw(self):
        """Aniq kasr (Fraction): 94,5 kabi chegaradagi qiymat float xatosi bilan 94 bo'lib qolmasin."""
        return self.skills_part + self.trust_part + self.region_part

    @property
    def percent(self):
        return round_half_up(self.raw)

    @property
    def all_proctored(self):
        return bool(self.rows) and all(r.proctored for r in self.rows)


def round_half_up(value):
    """Oddiy yaxlitlash, 0,5 yuqoriga. Python round() 94,5 ni 94 qiladi, bu TZ ga zid."""
    return math.floor(Fraction(value) + Fraction(1, 2))


def same_region(a, b):
    """Viloyat nomlarini katta-kichik harfga qaramay solishtiradi."""
    return bool(a and b) and a.strip().casefold() == b.strip().casefold()


def build_match(student, requirements, results_by_skill, vacancy):
    """requirements: VacancyRequirement ro'yxati, results_by_skill: {skill_id: SkillResult}."""
    rows = [SkillRow(skill=r.skill, required=r.min_level, result=results_by_skill.get(r.skill_id)) for r in requirements]
    return Match(student=student, rows=rows, region_ok=same_region(student.region, vacancy.region), is_remote=vacancy.is_remote)


def rank_candidates(vacancy, proctored_only=False):
    """Kamida bitta talab qilingan ko'nikmada natijasi bor nomzodlar, foiz bo'yicha kamayib.

    Demo vakansiyada faqat demo nomzodlar, haqiqiyda faqat haqiqiylar chiqadi.
    «Faqat OTM nazoratida»: barcha talab qilingan ko'nikma OTM nazoratida topshirilgan.
    """
    requirements = list(vacancy.requirements.select_related("skill"))
    skill_ids = [r.skill_id for r in requirements]
    results = SkillResult.objects.filter(
        skill_id__in=skill_ids, student__is_demo=vacancy.employer.is_demo
    ).select_related("student", "skill", "attempt")
    by_student = {}
    for result in results:
        by_student.setdefault(result.student, {})[result.skill_id] = result
    matches = [build_match(student, requirements, res, vacancy) for student, res in by_student.items()]
    if proctored_only:
        matches = [m for m in matches if m.all_proctored]
    matches.sort(key=lambda m: (-m.raw, m.student.full_name))
    return matches
