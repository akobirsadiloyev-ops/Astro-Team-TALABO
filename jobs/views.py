from django.shortcuts import render

from accounts.session import role_required


@role_required("employer")
def vacancy_new(request, employer):
    # Forma 2-bosqichda yoziladi.
    return render(request, "jobs/vacancy_new.html", {"employer": employer})
