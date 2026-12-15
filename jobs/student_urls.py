from django.urls import path

from . import student_views

app_name = "tjobs"

urlpatterns = [
    path("ishlar/", student_views.student_jobs, name="student_jobs"),
    path("ariza/<int:vacancy_id>/", student_views.apply, name="apply"),
]
