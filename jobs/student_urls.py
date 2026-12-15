from django.urls import path

from . import offer_views, student_views

app_name = "tjobs"

urlpatterns = [
    path("ishlar/", student_views.student_jobs, name="student_jobs"),
    path("ariza/<int:vacancy_id>/", student_views.apply, name="apply"),
    path("taklif/<int:offer_id>/javob/", offer_views.offer_respond, name="offer_respond"),
]
