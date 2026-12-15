"""Talaba uchun moslik tahlili va «Yo'l ko'rsatuvchi». Hammasini kod hisoblaydi.

Foiz faqat jobs.matching orqali chiqadi: formula bu yerda qayta yozilmaydi. «Agar ko'tarsam-chi?»
holati ham shu formulaga taxminiy natija berib hisoblanadi. AI faqat «nimani birinchi o'rganish»
haqida qisqa izoh yozadi, foiz, daraja va ballga tegmaydi.
"""

from dataclasses import dataclass, field

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.template.loader import render_to_string
from django.views.decorators.http import require_POST

from accounts.session import role_required
from ai import analysis as ai_analysis
from ai import client as ai_client
from skills import scoring
from skills.models import SkillResult

from .matching import attach_questions, build_match
from .student_views import visible_vacancies

PASS_PERCENT = 80          # «Yo'l ko'rsatuvchi»: shu foizdan (shu jumladan) yuqori vakansiyalar sanaladi
MAX_LEVEL = 4              # bazada daraja 1–4
PLAN_URL = "/t/reja/yangi/"
SESSION_KEY = "analysis_ai"


@dataclass
class Raised:
    """Taxminiy natija: daraja ko'tarildi, ishonch balli va OTM belgisi o'sha-o'sha qoladi."""

    level: int
    trust: int = 0
    is_proctored: bool = False
    attempt: object = None


def plan_url(skill, level, vacancy=None):
    url = f"{PLAN_URL}?skill={skill.code}&to={level}"
    return f"{url}&vakansiya={vacancy.pk}" if vacancy is not None else url


def results_by_skill(student):
    return {r.skill_id: r for r in SkillResult.objects.filter(student=student).select_related("skill", "attempt")}


def raised(results, skill, level):
    """results nusxasi: shu ko'nikma darajasi level bo'lgan holat."""
    current = results.get(skill.pk)
    copy = dict(results)
    copy[skill.pk] = Raised(
        level=level,
        trust=current.trust if current else 0,
        is_proctored=bool(current and current.is_proctored),
    )
    return copy


# ---------- Moslik tahlili ----------


def trust_breakdown(row):
    """I = 5S + max(0, 20 − 10T) + 30N qismlari. Urinishsiz (demo) natijada tarkib yo'q: None."""
    attempt = row.result.attempt if row.result else None
    if attempt is None:
        return None
    parts = scoring.trust_parts(attempt.interview_score, attempt.tab_exits, attempt.session_id is not None)
    parts["s"] = attempt.interview_score
    parts["t"] = attempt.tab_exits
    return parts


@dataclass
class RowView:
    row: object
    trust_parts: dict = None
    gap: int = 0
    if_met: int = None       # talabga yetsa M necha foiz bo'ladi
    plan_url: str = ""


@dataclass
class Analysis:
    vacancy: object
    match: object
    rows: list = field(default_factory=list)
    first: RowView = None     # birinchi o'rganiladigan ko'nikma (kod tanlaydi)

    @property
    def gaps(self):
        return [r for r in self.rows if not r.row.ok]

    def ai_facts(self):
        """AI'ga ketadigan ma'lumot: ism, viloyat va korxona nomi yo'q, faqat ko'nikma va sonlar."""
        return {
            "vakansiya": self.vacancy.title,
            "moslik_foizi": self.match.base_percent,
            "talablar": [
                {
                    "konikma": r.row.skill.name,
                    "kerak": r.row.required_label,
                    "menda": r.row.level_label,
                    "yetadi": r.row.ok,
                    "ishonch_balli": r.row.trust,
                    "otm_nazoratida": r.row.proctored,
                    "testi_bor": r.row.skill.is_active,
                }
                for r in self.rows
            ],
            "birinchi": self.first.row.skill.name if self.first else None,
        }

    def signature(self):
        """AI izohi keshi shu holatga bog'lanadi: daraja yoki ball o'zgarsa izoh qayta so'raladi."""
        return [self.vacancy.pk, self.match.base_percent] + [
            [r.row.skill.code, r.row.level, r.row.trust] for r in self.rows
        ]


def analyse(student, vacancy, results=None):
    results = results_by_skill(student) if results is None else results
    requirements = list(vacancy.requirements.select_related("skill"))
    match = build_match(student, requirements, results, vacancy)
    attach_questions([match], vacancy)
    views = []
    for row in match.rows:
        view = RowView(row=row, trust_parts=trust_breakdown(row))
        if not row.ok:
            view.gap = row.required - (row.level or 0)
            view.if_met = build_match(student, requirements, raised(results, row.skill, row.required), vacancy).base_percent
            view.plan_url = plan_url(row.skill, row.required, vacancy)
        views.append(view)
    gaps = [v for v in views if not v.row.ok]
    # Birinchi qadam: testi ochiq ko'nikma, keyin eng kichik farq (tez yopiladi), keyin eng katta o'sish.
    first = min(gaps, key=lambda v: (not v.row.skill.is_active, v.gap, -v.if_met, v.row.skill.name), default=None)
    return Analysis(vacancy=vacancy, match=match, rows=views, first=first)


def cached_ai(request, analysis):
    store = request.session.get(SESSION_KEY, {})
    item = store.get(str(analysis.vacancy.pk))
    if item and item.get("sig") == analysis.signature():
        return item["data"]
    return None


def explain(request, analysis):
    """AI izohi: {"text", "steps"} yoki None. Muvaffaqiyatli javob sessiyada saqlanadi."""
    cached = cached_ai(request, analysis)
    if cached is not None:
        return cached
    data = ai_analysis.explain_gaps(analysis.ai_facts(), request=request)
    if data is not None:
        store = request.session.get(SESSION_KEY, {})
        store[str(analysis.vacancy.pk)] = {"sig": analysis.signature(), "data": data}
        request.session[SESSION_KEY] = store
    return data


def ai_state(request, analysis, run=False):
    """Shablon uchun: off (kalit yo'q), done (izoh bor), failed (AI javob bermadi), wait (JS so'raydi), none (kamchilik yo'q)."""
    if not analysis.gaps:
        return {"state": "none"}
    if not ai_client.is_enabled():
        return {"state": "off"}
    data = explain(request, analysis) if run else cached_ai(request, analysis)
    if data is not None:
        return {"state": "done", "data": data}
    return {"state": "failed" if run else "wait"}


@role_required("student")
def analysis(request, student, vacancy_id):
    vacancy = get_object_or_404(visible_vacancies(student), pk=vacancy_id)
    result = analyse(student, vacancy)
    # JS yo'q bo'lsa ?izoh=1 izohni shu so'rovda tayyorlaydi.
    ai = ai_state(request, result, run=request.GET.get("izoh") == "1")
    return render(request, "jobs/analysis.html", {
        "student": student, "vacancy": vacancy, "a": result, "m": result.match, "ai": ai, "ai_wait": {"state": "wait"},
    })


@require_POST
@role_required("student")
def analysis_ai(request, student, vacancy_id):
    """Sahifa ochilgach JS shu manzildan AI izohini so'raydi. Kod tahlili AI'siz ham to'liq."""
    vacancy = get_object_or_404(visible_vacancies(student), pk=vacancy_id)
    result = analyse(student, vacancy)
    ai = ai_state(request, result, run=True)
    html = render_to_string("jobs/_analysis_ai.html", {"ai": ai, "vacancy": vacancy}, request=request)
    return JsonResponse({"ok": ai["state"] == "done", "state": ai["state"], "html": html})


# ---------- «Yo'l ko'rsatuvchi» ----------


@dataclass
class GuideOption:
    skill: object
    level: int = None         # hozirgi daraja (None: natija yo'q)
    target: int = 1
    gained: list = field(default_factory=list)   # 80% ga yangi yetadigan vakansiyalar

    @property
    def level_label(self):
        return self.skill.level_label(self.level) if self.level else "yo'q"

    @property
    def target_label(self):
        return self.skill.level_label(self.target)

    @property
    def plan_url(self):
        return plan_url(self.skill, self.target)


@dataclass
class Guide:
    total: int = 0            # ko'rinadigan faol vakansiyalar
    passing: int = 0          # hozir PASS_PERCENT va undan yuqori
    options: list = field(default_factory=list)   # foyda beradigan variantlar, eng yaxshisi birinchi

    @property
    def best(self):
        return self.options[0] if self.options else None

    @property
    def after(self):
        return self.passing + len(self.best.gained) if self.best else self.passing


def guide(student):
    """Bitta ko'nikma bir pog'ona ko'tarilsa nechta vakansiya 80% dan o'tadi. Son bazadan sanaladi.

    Faqat testi ochiq ko'nikmalar ko'riladi: darajani faqat test bilan ko'tarish mumkin.
    Ishonch balli va OTM belgisi o'zgarmaydi deb olinadi (oshirib ko'rsatilmaydi).
    """
    results = results_by_skill(student)
    vacancies = list(visible_vacancies(student))
    requirements = {v.pk: list(v.requirements.all()) for v in vacancies}

    def passing(res):
        return {
            v.pk for v in vacancies if build_match(student, requirements[v.pk], res, v).percent >= PASS_PERCENT
        }

    now = passing(results)
    skills = {r.skill.pk: r.skill for reqs in requirements.values() for r in reqs if r.skill.is_active}
    options = []
    for skill in skills.values():
        current = results.get(skill.pk)
        level = current.level if current else None
        if level is not None and level >= MAX_LEVEL:
            continue
        target = (level or 0) + 1
        after = passing(raised(results, skill, target))
        gained = [v for v in vacancies if v.pk in after and v.pk not in now]
        if gained:
            options.append(GuideOption(skill=skill, level=level, target=target, gained=gained))
    options.sort(key=lambda o: (-len(o.gained), o.skill.name))
    return Guide(total=len(vacancies), passing=len(now), options=options)
