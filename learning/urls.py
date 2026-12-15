from django.urls import path

from . import views

app_name = "learning"

# config/urls.py da "t/" ostida ulanadi.
urlpatterns = [
    path("reja/yangi/", views.plan_new, name="plan_new"),
    path("reja/<int:plan_id>/", views.plan, name="plan"),
    path("dars/<int:lesson_id>/", views.lesson, name="lesson"),
    path("dars/<int:lesson_id>/yarat/", views.lesson_generate, name="lesson_generate"),
    path("sertifikat/<slug:cert_id>/", views.certificate, name="certificate"),
]
