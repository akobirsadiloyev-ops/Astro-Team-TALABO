from django.urls import path

from . import offer_views, views

app_name = "jobs"

urlpatterns = [
    path("vakansiya/yangi/", views.vacancy_new, name="vacancy_new"),
    path("vakansiya/ai/", views.vacancy_ai, name="vacancy_ai"),
    path("vakansiya/<int:vacancy_id>/nomzodlar/", views.candidates, name="candidates"),
    path("vakansiya/<int:vacancy_id>/ai-xulosa/", views.candidates_ai_summary, name="candidates_ai_summary"),
    path("vakansiya/<int:vacancy_id>/taklif/<int:student_id>/", offer_views.offer_send, name="offer_send"),
]
