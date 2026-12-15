from django.contrib import messages
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from integrations.company import get_company_registry
from integrations.identity import ROLE_PROCTOR, ROLE_STUDENT, get_identity_provider
from proctoring.models import AuditLog
from skills.models import Skill, TestAttempt
from skills.seed import bank_missing

from . import local_auth, pricing
from . import status as site_status
from .demo import reset_demo
from .forms import EmployerLoginForm, EmployerRegisterForm, StudentReturnForm, StudentTryForm
from .models import Credential, Employer, Proctor, Student
from .session import ROLES, current, login_role, logout_role, role_required

ROLE_NAMES = {"student": "talaba", "employer": "ish beruvchi", "proctor": "nazoratchi"}


def actor(role, obj):
    return f"{ROLE_NAMES[role]} #{obj.pk} {obj}"


def home(request):
    return render(request, "accounts/home.html")


@require_POST
def demo_restart(request):
    """demo_reset bilan bir xil ish: faqat demo ma'lumot tiklanadi, keyin uch rol sessiyadan chiqadi."""
    reset_demo()
    for role in ROLES:
        logout_role(request, role)
    messages.success(request, "Demo qayta boshlandi. Rolni tanlang.")
    return redirect("accounts:home")


def student_login(request):
    provider = get_identity_provider()
    if request.method == "POST":
        person = provider.verify(request.POST.get("person", ""), ROLE_STUDENT)
        if person is None:
            messages.error(request, "Ro'yxatdan bitta talabani tanlang.")
        else:
            student, _ = Student.objects.update_or_create(
                external_id=person.external_id,
                defaults={
                    "full_name": person.full_name,
                    "region": person.region,
                    "graduation_year": person.graduation_year,
                    "is_demo": provider.is_demo,
                },
            )
            login_role(request, "student", student)
            AuditLog.record(actor("student", student), "kirish", provider.name)
            return redirect("accounts:student_profile")
    return render_student_login(request, provider)


def render_student_login(request, provider=None, try_form=None, status=200):
    provider = provider or get_identity_provider()
    return render(
        request,
        "accounts/student_login.html",
        {"provider": provider, "people": provider.choices(ROLE_STUDENT), "try_form": try_form or StudentTryForm()},
        status=status,
    )


@role_required("student")
def student_profile(request, student):
    results = student.skill_results.select_related("skill", "attempt").order_by("skill__name")
    in_progress = set(
        student.attempts.filter(status=TestAttempt.STATUS_TEST).values_list("skill_id", flat=True)
    )
    tests = [
        {"skill": skill, "in_progress": skill.pk in in_progress, "ready": not bank_missing(skill)}
        for skill in Skill.objects.filter(is_active=True)
    ]
    return render(request, "accounts/student_profile.html", {"student": student, "results": results, "tests": tests})


def employer_login(request):
    registry = get_company_registry()
    stir = ""
    if request.method == "POST":
        stir = request.POST.get("stir", "").strip()
        company = registry.lookup(stir)
        if company is None:
            messages.error(request, "STIR 9 ta raqamdan iborat bo'lishi kerak.")
        elif local_auth.has_password(company.stir):
            # Parol bilan ro'yxatdan o'tgan korxonaga faqat STIR bilan kirib bo'lmaydi.
            messages.error(request, "Bu STIR parol bilan ro'yxatdan o'tgan. «Parol bilan kirish» orqali kiring.")
        else:
            employer, _ = Employer.objects.get_or_create(
                stir=company.stir,
                defaults={"name": company.name, "region": company.region, "is_demo": registry.is_demo},
            )
            login_role(request, "employer", employer)
            AuditLog.record(actor("employer", employer), "kirish", registry.name)
            return redirect("jobs:vacancy_new")
    return render(request, "accounts/employer_login.html", {"registry": registry, "companies": registry.suggestions(), "stir": stir})


def proctor_login(request):
    provider = get_identity_provider()
    if request.method == "POST":
        person = provider.verify(request.POST.get("person", ""), ROLE_PROCTOR)
        if person is None:
            messages.error(request, "Ro'yxatdan nazoratchini tanlang.")
        else:
            proctor, _ = Proctor.objects.update_or_create(
                external_id=person.external_id,
                defaults={"full_name": person.full_name, "university": person.university},
            )
            login_role(request, "proctor", proctor)
            AuditLog.record(actor("proctor", proctor), "kirish", provider.name)
            return redirect("proctoring:session")
    return render(request, "accounts/proctor_login.html", {"provider": provider, "people": provider.choices(ROLE_PROCTOR)})


@require_POST
def logout(request, role):
    obj = current(request, role)
    if obj:
        AuditLog.record(actor(role, obj), "chiqish")
    logout_role(request, role)
    return redirect("accounts:home")


# ---------- Haqiqiy foydalanuvchi (TZ: «Haqiqiy foydalanuvchilar») ----------


@require_POST
def student_try(request):
    """«O'zim sinab ko'raman»: faqat taxallus va rozilik. PIN qo'yilsa keyin qaytib kirish mumkin."""
    form = StudentTryForm(request.POST)
    if not form.is_valid():
        return render_student_login(request, try_form=form, status=400)
    nickname, pin = form.cleaned_data["nickname"], form.cleaned_data["pin"]
    try:
        with transaction.atomic():
            student = Student.objects.create(full_name=nickname, is_demo=False)
            if pin:
                local_auth.create_credential(Credential.ROLE_STUDENT, nickname, pin, student)
    except IntegrityError:
        form.add_error("nickname", "Bu taxallus band. Boshqasini tanlang yoki PIN bilan qayting.")
        return render_student_login(request, try_form=form, status=400)
    login_role(request, "student", student)
    AuditLog.record(actor("student", student), "ro'yxatdan o'tdi", local_auth.TRY_SOURCE + (", PIN bilan" if pin else ""))
    AuditLog.record(actor("student", student), "kirish", local_auth.TRY_SOURCE)
    if pin:
        messages.success(request, "Xush kelibsiz! Qaytib kirish uchun taxallus va PIN kerak bo'ladi.")
    else:
        messages.success(request, "Xush kelibsiz! PIN qo'ymadingiz: chiqib ketsangiz, bu profilga qaytib bo'lmaydi.")
    return redirect("accounts:student_profile")


def student_return(request):
    """Taxallus va PIN bilan qaytish. Brute-force: local_auth dagi limit."""
    form = StudentReturnForm(request.POST or None)
    status = 200
    if request.method == "POST" and form.is_valid():
        student, error = local_auth.authenticate(request, Credential.ROLE_STUDENT, form.cleaned_data["nickname"], form.cleaned_data["pin"])
        if student is not None:
            login_role(request, "student", student)
            AuditLog.record(actor("student", student), "kirish", local_auth.LOGIN_SOURCE)
            return redirect("accounts:student_profile")
        form.add_error(None, error)
        status = 429 if error == local_auth.blocked_message() else 200
    return render(request, "accounts/password_login.html", {"form": form, "role": "student"}, status=status)


def employer_register(request):
    form = EmployerRegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            with transaction.atomic():
                employer = Employer.objects.create(name=data["name"], stir=data["stir"], region=data.get("region", ""), is_demo=False)
                local_auth.create_credential(Credential.ROLE_EMPLOYER, data["stir"], data["password"], employer)
        except IntegrityError:
            form.add_error("stir", "Bu STIR bilan korxona allaqachon bor.")
        else:
            login_role(request, "employer", employer)
            AuditLog.record(actor("employer", employer), "ro'yxatdan o'tdi", local_auth.EMPLOYER_SOURCE)
            AuditLog.record(actor("employer", employer), "kirish", local_auth.EMPLOYER_SOURCE)
            messages.success(request, "Korxona ro'yxatdan o'tdi. Birinchi vakansiyani joylang.")
            return redirect("jobs:vacancy_new")
    return render(request, "accounts/register_employer.html", {"form": form, "registry": get_company_registry()})


def employer_password_login(request):
    form = EmployerLoginForm(request.POST or None)
    status = 200
    if request.method == "POST" and form.is_valid():
        employer, error = local_auth.authenticate(request, Credential.ROLE_EMPLOYER, form.cleaned_data["stir"], form.cleaned_data["password"])
        if employer is not None:
            login_role(request, "employer", employer)
            AuditLog.record(actor("employer", employer), "kirish", local_auth.EMPLOYER_SOURCE)
            return redirect("jobs:vacancy_new")
        form.add_error(None, error)
        status = 429 if error == local_auth.blocked_message() else 200
    return render(request, "accounts/password_login.html", {"form": form, "role": "employer"}, status=status)


# ---------- /narxlar/ ----------


def pricing_page(request):
    return render(
        request,
        "accounts/pricing.html",
        {"plans": pricing.plans(), "note": pricing.PRICING_NOTE, "no_charge": pricing.NO_CHARGE_NOTE},
    )


# ---------- /holat/ ----------


def status_page(request):
    """Ochiq holat sahifasi: faqat haqiqiy foydalanuvchilar bazadan sanaladi.

    ?format=json monitoring uchun. Baza ishlasa 200, ishlamasa 503.
    """
    data = site_status.collect()
    code = 200 if data["ok"] else 503
    if request.GET.get("format") == "json":
        response = JsonResponse(data, status=code, json_dumps_params={"ensure_ascii": False})
    else:
        response = render(request, "accounts/status.html", {"s": data}, status=code)
    response["Cache-Control"] = "no-store"
    return response


@role_required("student")
def student_resume(request, student):
    from .resume import resume_context

    return render(request, "accounts/resume.html", {**resume_context(student), "back_url": "accounts:student_profile"})


@role_required("employer")
def candidate_resume(request, employer, vacancy_id, student_id):
    # Faqat o'z vakansiyasining reytingidagi nomzod: boshqasi 404.
    from django.http import Http404
    from django.shortcuts import get_object_or_404

    from jobs.matching import rank_candidates
    from jobs.models import Vacancy

    from .resume import resume_context

    vacancy = get_object_or_404(Vacancy, pk=vacancy_id, employer=employer)
    match = next((m for m in rank_candidates(vacancy) if m.student.pk == student_id), None)
    if match is None:
        raise Http404
    return render(request, "accounts/resume.html", {**resume_context(match.student), "vacancy": vacancy})
