from django.urls import path

from . import analysis, offer_views, student_views

app_name = "tjobs"

urlpatterns = [
    path("ishlar/", student_views.student_jobs, name="student_jobs"),
    path("ishlar/<int:vacancy_id>/", analysis.analysis, name="analysis"),
    path("ishlar/<int:vacancy_id>/izoh/", analysis.analysis_ai, name="analysis_ai"),
    path("ariza/<int:vacancy_id>/", student_views.apply, name="apply"),
    path("taklif/<int:offer_id>/javob/", offer_views.offer_respond, name="offer_respond"),
]
