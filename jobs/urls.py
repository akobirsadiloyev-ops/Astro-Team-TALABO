from django.urls import path

from . import views

app_name = "jobs"

urlpatterns = [
    path("vakansiya/yangi/", views.vacancy_new, name="vacancy_new"),
    path("vakansiya/ai/", views.vacancy_ai, name="vacancy_ai"),
    path("vakansiya/<int:vacancy_id>/nomzodlar/", views.candidates, name="candidates"),
]
