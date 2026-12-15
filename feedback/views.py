"""Natija sahifasidagi fikr: 1–5 baho va izoh. Bitta urinishga bitta fikr."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.session import role_required
from skills.models import TestAttempt

from .forms import FeedbackForm
from .models import Feedback

THANKS = "Rahmat! Fikringiz qabul qilindi."


@require_POST
@role_required("student")
def submit(request, student, attempt_id):
    # Faqat o'z urinishi: boshqa talabaniki 404.
    attempt = get_object_or_404(TestAttempt, pk=attempt_id, student=student)
    back = reverse("skills:result", kwargs={"attempt_id": attempt.pk}) + "#fikr"
    if Feedback.objects.filter(student=student, attempt=attempt).exists():
        messages.success(request, "Bu test uchun fikringiz allaqachon bor. Rahmat!")
        return redirect(back)
    form = FeedbackForm(request.POST)
    if not form.is_valid():
        messages.error(request, next(iter(form.errors.values()))[0])
        return redirect(back)
    Feedback.objects.create(student=student, attempt=attempt, rating=form.cleaned_data["rating"], comment=form.cleaned_data["comment"])
    messages.success(request, THANKS)
    return redirect(back)
