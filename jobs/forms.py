from django import forms

from accounts.regions import REGION_CHOICES
from skills.models import Skill

from .models import Vacancy

MAX_REQUIREMENTS = 5
MAX_QUESTIONS = 3
# Jismoniy sharoit (TZ: og'ir yuk, balandlik, tungi smena, ochiq havo). Ballga aylanmaydi:
# nomzod «Tayyorman» yoki «Tayyor emasman» deydi, ish beruvchi «O'zi bildirgan» deb ko'radi.
# Yagona ro'yxat: forma, ariza sahifasi va «Nega mos?» shu nomlarni ishlatadi.
CONDITIONS = [
    ("heavy", "Og'ir yuk ko'tarish"),
    ("height", "Balandlikda ishlash"),
    ("night", "Tungi smena"),
    ("outdoor", "Ochiq havoda ishlash"),
]
CONDITION_LABELS = dict(CONDITIONS)
RUBRIC_ERROR = "Har savolga «yaxshi javobda nima bo'lishi kerak» mezonini yozing. Mezonsiz savol saqlanmaydi."
TEXT_ERROR = "Mezon yozilgan, lekin savolning o'zi yo'q."


def condition_label(code):
    return CONDITION_LABELS.get(code, code)


def known_conditions(codes):
    """Faqat ro'yxatdagi sharoitlar, tartib CONDITIONS bo'yicha, takrorsiz."""
    codes = set(codes or [])
    return [code for code, _ in CONDITIONS if code in codes]


class VacancyForm(forms.ModelForm):
    region = forms.ChoiceField(label="Viloyat", choices=REGION_CHOICES)
    salary = forms.CharField(label="Maosh (so'm)", required=False)

    class Meta:
        model = Vacancy
        fields = ["title", "region", "city", "is_remote", "salary"]
        labels = {"title": "Lavozim", "city": "Shahar yoki tuman", "is_remote": "Masofaviy ish"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].widget.attrs["placeholder"] = "Masalan: Ofis menejeri"
        self.fields["city"].widget.attrs["placeholder"] = "Ixtiyoriy"
        self.fields["salary"].widget.attrs.update({"placeholder": "5 000 000", "inputmode": "numeric"})

    def clean_salary(self):
        raw = "".join(ch for ch in self.cleaned_data.get("salary", "") if ch.isdigit())
        if not raw:
            return None
        value = int(raw)
        if value > 1_000_000_000:
            raise forms.ValidationError("Maosh juda katta.")
        return value


def parse_requirements(post):
    """Formadagi req_skill / req_level juftlari. Natija: ([(skill, level)], xatolar)."""
    skills = {s.code: s for s in Skill.objects.all()}
    rows, errors, seen = [], [], set()
    for code, level in zip(post.getlist("req_skill"), post.getlist("req_level")):
        if not code:
            continue
        skill = skills.get(code)
        if skill is None or not level.isdigit() or not 1 <= int(level) <= 4:
            errors.append("Ko'nikma yoki daraja noto'g'ri tanlangan.")
            continue
        if code in seen:
            errors.append(f"{skill.name} ikki marta tanlangan.")
            continue
        seen.add(code)
        rows.append((skill, int(level)))
    if not rows and not errors:
        errors.append("Kamida bitta ko'nikma va darajani tanlang.")
    return rows[:MAX_REQUIREMENTS], errors


def parse_questions(post):
    """Korxona savollari (vq_text / vq_rubric). Mezonsiz savol saqlanmaydi. Natija: ([(matn, mezon)], xatolar)."""
    rows, errors = [], []
    for text, rubric in zip(post.getlist("vq_text"), post.getlist("vq_rubric")):
        text, rubric = text.strip()[:500], rubric.strip()[:1000]
        if not text and not rubric:
            continue
        if not rubric and RUBRIC_ERROR not in errors:
            errors.append(RUBRIC_ERROR)
        if not text and TEXT_ERROR not in errors:
            errors.append(TEXT_ERROR)
        rows.append((text, rubric))
    if len(rows) > MAX_QUESTIONS:
        errors.append(f"Ko'pi bilan {MAX_QUESTIONS} ta savol.")
    return rows[:MAX_QUESTIONS], errors
