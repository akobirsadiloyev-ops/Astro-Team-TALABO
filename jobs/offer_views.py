"""«Taklif» tugmasi: ish beruvchi yuboradi, talaba qabul qiladi yoki rad etadi.

Ikkala POST ham TalaboAI.postJSON (format=json) va oddiy forma bilan ishlaydi.
Begona vakansiya, reytingda yo'q nomzod yoki begona taklif: 404.
"""

from django.contrib import messages
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.session import role_required
from proctoring.models import AuditLog

from .matching import rank_candidates
from .models import Vacancy
from .offers import MESSAGE_MAX, Offer
from .views import actor as employer_actor

ACTIONS = {"accept": Offer.STATUS_ACCEPTED, "decline": Offer.STATUS_DECLINED}
AUDIT_ACTIONS = {Offer.STATUS_ACCEPTED: "taklif qabul qilindi", Offer.STATUS_DECLINED: "taklif rad etildi"}


def wants_json(request):
    return request.POST.get("format") == "json"


def student_actor(student):
    return f"talaba #{student.pk} {student}"


def offer_object(offer):
    return f"taklif #{offer.pk}: vakansiya #{offer.vacancy_id} → talaba #{offer.student_id}"


def failure(request, text, fallback_url, status=400):
    if wants_json(request):
        return JsonResponse({"ok": False, "message": text}, status=status)
    messages.error(request, text)
    return redirect(fallback_url)


def skip_offer_script(request):
    """JSON javobdagi HTML'ga skript qayta qo'shilmasin: sahifada u allaqachon bor."""
    request._offer_script_done = True


@require_POST
@role_required("employer")
def offer_send(request, employer, vacancy_id, student_id):
    # Faqat o'z vakansiyasi va faqat shu vakansiya reytingidagi nomzod. Demo korxona faqat demo talabani ko'radi.
    vacancy = get_object_or_404(Vacancy.objects.select_related("employer"), pk=vacancy_id, employer=employer)
    student = next((m.student for m in rank_candidates(vacancy) if m.student.pk == student_id), None)
    if student is None:
        raise Http404("Nomzod bu vakansiya reytingida yo'q")

    back = reverse("jobs:candidates", args=[vacancy.pk]) + f"#nomzod-{student.pk}"
    message = (request.POST.get("message") or "").strip()
    if len(message) > MESSAGE_MAX:
        return failure(request, f"Xabar {MESSAGE_MAX} belgidan oshmasin.", back)

    offer, created = Offer.objects.get_or_create(vacancy=vacancy, student=student, defaults={"message": message})
    if created:
        AuditLog.record(employer_actor(employer), "taklif yuborildi", offer_object(offer))

    if wants_json(request):
        skip_offer_script(request)
        html = render_to_string("jobs/_offer_button.html", {"vacancy": vacancy, "student": student}, request=request)
        return JsonResponse({"ok": True, "created": created, "status": offer.status, "label": offer.get_status_display(), "html": html})
    if created:
        messages.success(request, f"{student.full_name}ga taklif yuborildi.")
    return redirect(back)


@require_POST
@role_required("student")
def offer_respond(request, student, offer_id):
    # Faqat o'z taklifi: boshqa talabaniki 404.
    offer = get_object_or_404(Offer.objects.select_related("vacancy__employer"), pk=offer_id, student=student)
    back = request.POST.get("next") or ""
    if not url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        back = reverse("tjobs:student_jobs")

    status = ACTIONS.get(request.POST.get("action"))
    if status is None:
        return failure(request, "Qabul qilish yoki rad etishni tanlang.", back)

    # Javob bir marta beriladi. Shartli update ikki bosishda ikki yozuv qoldirmaydi.
    now = timezone.now()
    updated = Offer.objects.filter(pk=offer.pk, status=Offer.STATUS_SENT).update(status=status, responded_at=now)
    if not updated:
        return failure(request, "Bu taklifga javob berilgan.", back, status=409)
    offer.status, offer.responded_at = status, now
    AuditLog.record(student_actor(student), AUDIT_ACTIONS[status], offer_object(offer))

    if wants_json(request):
        skip_offer_script(request)
        html = render_to_string("jobs/_offer_card.html", {"offer": offer, "next": back}, request=request)
        return JsonResponse({"ok": True, "status": offer.status, "label": offer.student_label, "html": html})
    messages.success(request, "Taklif qabul qilindi." if status == Offer.STATUS_ACCEPTED else "Taklif rad etildi.")
    return redirect(back)
