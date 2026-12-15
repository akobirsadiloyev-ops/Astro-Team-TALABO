from django.contrib import messages
from django.shortcuts import redirect, render

from accounts.session import role_required
from skills import scoring
from skills.models import TestAttempt

from . import services


def live_rows(session):
    """Nazoratchi ko'radigan qism: ism, nechanchi savol, tab chiqishlari, holat. Savol, javob va ball yo'q."""
    rows = []
    attempts = session.attempts.select_related("student", "skill").order_by("started_at")
    for attempt in attempts:
        answered = attempt.items.filter(answered_at__isnull=False).count()
        running = attempt.status == TestAttempt.STATUS_TEST
        rows.append(
            {
                "name": attempt.student.full_name,
                "skill": attempt.skill.name,
                "question": min(answered + 1, scoring.QUESTIONS_PER_TEST) if running else None,
                "total": scoring.QUESTIONS_PER_TEST,
                "tab_exits": attempt.tab_exits,
                "status": attempt.status,
                "status_label": attempt.get_status_display(),
            }
        )
    return rows


def live_context(session):
    return {
        "current_session": session,
        "code": services.current_code(session),
        "seconds_left": services.seconds_to_next_code(session),
        "expires_at": services.expires_at(session),
        "rows": live_rows(session),
        "max_tab_exits": scoring.MAX_TAB_EXITS,
    }


@role_required("proctor")
def session(request, proctor):
    """Seans ochish va yopish. Nazoratchi natijaga ta'sir qiladigan hech narsa qila olmaydi."""
    current = services.open_session_for(proctor)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "open" and current is None:
            room = request.POST.get("room", "").strip()
            if not room:
                messages.error(request, "Xona nomini yozing.")
            else:
                services.open_session(proctor, room, services.client_ip(request))
        elif action == "close" and current is not None:
            services.close_session(current, proctor)
            messages.success(request, "Seans yopildi.")
        return redirect("proctoring:session")

    context = {"proctor": proctor, "current_session": current}
    if current is not None:
        context.update(live_context(current))
    return render(request, "proctoring/session.html", context)


@role_required("proctor")
def session_live(request, proctor):
    """Har 3 soniyada yangilanadigan qism."""
    current = services.open_session_for(proctor)
    if current is None:
        return render(request, "proctoring/_live_closed.html")
    return render(request, "proctoring/_live.html", live_context(current))
