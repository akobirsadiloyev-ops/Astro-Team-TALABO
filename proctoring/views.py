from django.shortcuts import render

from accounts.session import role_required


@role_required("proctor")
def session(request, proctor):
    # Seans ochish, kod va jurnal 3-bosqichda yoziladi.
    current_session = proctor.sessions.filter(closed_at__isnull=True).first()
    return render(request, "proctoring/session.html", {"proctor": proctor, "current_session": current_session})
