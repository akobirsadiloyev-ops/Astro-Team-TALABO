from django import forms

from accounts.regions import REGION_CHOICES
from skills.models import Skill

from .models import Vacancy

MAX_REQUIREMENTS = 5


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
