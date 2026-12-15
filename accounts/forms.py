"""Haqiqiy foydalanuvchi formalari.

Talaba faqat taxallus kiritadi (TZ: «Haqiqiy foydalanuvchilar»). Familiya, JSHSHIR, pasport va
telefon so'ralmaydi. Ish beruvchi: korxona nomi, STIR va parol.
"""

import re

from django import forms

from integrations.company import normalize_stir
from integrations.demo import demo_data

from .local_auth import normalize_login, password_errors
from .models import Credential, Employer
from .regions import REGION_CHOICES

NICKNAME_RE = re.compile(r"^[\w .'ʻ’`-]{2,40}$")
NICKNAME_MAX_DIGITS = 6  # ko'proq raqam bo'lsa telefon yoki JSHSHIR yozilgan bo'lishi mumkin
PIN_RE = re.compile(r"^\d{4,8}$")
CONSENT_TEXT = "Roziman: natija anonim statistikada ishlatiladi"
REGION_SELECT = [("", "Viloyatni tanlang")] + REGION_CHOICES

INPUT = "mt-1 w-full rounded-xl border border-navy/20 bg-white px-4 h-12 text-base focus:outline-none focus:ring-2 focus:ring-teal focus:border-teal"


def _styled(form):
    for name, field in form.fields.items():
        if not isinstance(field.widget, forms.CheckboxInput):
            field.widget.attrs.setdefault("class", INPUT)


def clean_nickname(raw):
    nickname = " ".join((raw or "").split())
    if not NICKNAME_RE.match(nickname) or not any(ch.isalpha() for ch in nickname):
        raise forms.ValidationError("Taxallus 2–40 belgi: harf, raqam, bo'shliq, nuqta yoki chiziqcha.")
    if sum(ch.isdigit() for ch in nickname) > NICKNAME_MAX_DIGITS:
        raise forms.ValidationError("Taxallusda telefon yoki boshqa raqam yozmang.")
    return nickname


def weak_pin(pin):
    """0000, 1234, 4321 kabi PIN taxmin qilinadi."""
    digits = [int(d) for d in pin]
    steps = {b - a for a, b in zip(digits, digits[1:])}
    return len(set(digits)) == 1 or steps in ({1}, {-1})


class StudentTryForm(forms.Form):
    """«O'zim sinab ko'raman»: taxallus, rozilik va ixtiyoriy PIN."""

    nickname = forms.CharField(label="Taxallus", max_length=60)
    pin = forms.CharField(label="PIN (ixtiyoriy)", required=False, max_length=8)
    consent = forms.BooleanField(label=CONSENT_TEXT, error_messages={"required": "Davom etish uchun rozilikni belgilang."})

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _styled(self)
        self.fields["nickname"].widget.attrs.update(placeholder="Masalan: Lola_22", autocomplete="nickname", autocapitalize="none")
        self.fields["pin"].widget.attrs.update(inputmode="numeric", pattern=r"\d{4,8}", placeholder="4–8 raqam", autocomplete="off")

    def clean_nickname(self):
        return clean_nickname(self.cleaned_data["nickname"])

    def clean_pin(self):
        pin = self.cleaned_data["pin"].strip()
        if not pin:
            return ""
        if not PIN_RE.match(pin):
            raise forms.ValidationError("PIN 4–8 ta raqam bo'lsin.")
        if weak_pin(pin):
            raise forms.ValidationError("Bu PIN juda oson topiladi. Boshqa raqam tanlang.")
        return pin

    def clean(self):
        cleaned = super().clean()
        nickname, pin = cleaned.get("nickname"), cleaned.get("pin")
        if nickname and pin and Credential.objects.filter(role=Credential.ROLE_STUDENT, login=normalize_login(nickname)).exists():
            self.add_error("nickname", "Bu taxallus band. Boshqasini tanlang yoki PIN bilan qayting.")
        return cleaned


class StudentReturnForm(forms.Form):
    nickname = forms.CharField(label="Taxallus", max_length=60)
    pin = forms.CharField(label="PIN", max_length=8, strip=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _styled(self)
        self.fields["nickname"].widget.attrs.update(autocomplete="username", autocapitalize="none")
        self.fields["pin"].widget = forms.PasswordInput(attrs={"class": INPUT, "inputmode": "numeric", "autocomplete": "current-password"})

    def clean_nickname(self):
        return normalize_login(self.cleaned_data["nickname"])


class EmployerRegisterForm(forms.Form):
    name = forms.CharField(label="Korxona nomi", min_length=2, max_length=160)
    stir = forms.CharField(label="STIR", max_length=20)
    region = forms.ChoiceField(label="Viloyat", choices=REGION_SELECT, required=False)
    password = forms.CharField(label="Parol", strip=False, max_length=256, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Parolni takrorlang", strip=False, max_length=256, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _styled(self)
        self.fields["name"].widget.attrs.update(placeholder="Masalan: Kogon Savdo MChJ", autocomplete="organization")
        self.fields["stir"].widget.attrs.update(inputmode="numeric", placeholder="9 ta raqam", autocomplete="username")

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())

    def clean_stir(self):
        stir = normalize_stir(self.cleaned_data["stir"])
        if not stir:
            raise forms.ValidationError("STIR 9 ta raqamdan iborat bo'lishi kerak.")
        if stir in {row["stir"] for row in demo_data()["employers"]}:
            raise forms.ValidationError("Bu demo korxona STIR i. O'z korxonangiz STIR ini kiriting.")
        if Employer.objects.filter(stir=stir).exists():
            raise forms.ValidationError("Bu STIR bilan korxona allaqachon bor. Parol bilan kiring yoki biz bilan bog'laning.")
        return stir

    def clean(self):
        cleaned = super().clean()
        password, password2 = cleaned.get("password"), cleaned.get("password2")
        if password and password != password2:
            self.add_error("password2", "Parollar bir xil emas.")
        elif password:
            for message in password_errors(password, login=cleaned.get("stir", ""), full_name=cleaned.get("name", "")):
                self.add_error("password", message)
        return cleaned


class EmployerLoginForm(forms.Form):
    stir = forms.CharField(label="STIR", max_length=20)
    password = forms.CharField(label="Parol", strip=False, max_length=256, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _styled(self)
        self.fields["stir"].widget.attrs.update(inputmode="numeric", placeholder="9 ta raqam", autocomplete="username")

    def clean_stir(self):
        stir = normalize_stir(self.cleaned_data["stir"])
        if not stir:
            raise forms.ValidationError("STIR 9 ta raqamdan iborat bo'lishi kerak.")
        return stir
