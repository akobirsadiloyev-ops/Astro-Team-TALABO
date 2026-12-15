from django.urls import path

from . import student_views
from . import analysis

app_name = "tjobs"

urlpatterns = [
    path("ishlar/", student_views.student_jobs, name="student_jobs"),
    path("ishlar/<int:vacancy_id>/", analysis.analysis, name="analysis"),
    path("ishlar/<int:vacancy_id>/izoh/", analysis.analysis_ai, name="analysis_ai"),
    path("ariza/<int:vacancy_id>/", student_views.apply, name="apply"),
]
