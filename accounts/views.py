from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from integrations.company import get_company_registry
from integrations.identity import ROLE_PROCTOR, ROLE_STUDENT, get_identity_provider
from proctoring.models import AuditLog

from .models import Employer, Proctor, Student
from .session import ROLES, current, login_role, logout_role, role_required

ROLE_NAMES = {"student": "talaba", "employer": "ish beruvchi", "proctor": "nazoratchi"}


def actor(role, obj):
    return f"{ROLE_NAMES[role]} #{obj.pk} {obj}"


def home(request):
    return render(request, "accounts/home.html")


@require_POST
def demo_restart(request):
    # Hozircha uch rolni sessiyadan chiqaradi. Demo bazani qaytarish demo_reset bilan 2-bosqichda ulanadi.
    for role in ROLES:
        obj = current(request, role)
        if obj:
            AuditLog.record(actor(role, obj), "demo qayta boshlandi")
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
    return render(request, "accounts/student_login.html", {"provider": provider, "people": provider.choices(ROLE_STUDENT)})


@role_required("student")
def student_profile(request, student):
    results = student.skill_results.select_related("skill").order_by("skill__name")
    return render(request, "accounts/student_profile.html", {"student": student, "results": results})


def employer_login(request):
    registry = get_company_registry()
    stir = ""
    if request.method == "POST":
        stir = request.POST.get("stir", "").strip()
        company = registry.lookup(stir)
        if company is None:
            messages.error(request, "STIR 9 ta raqamdan iborat bo'lishi kerak.")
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
