from django.urls import path

from . import views

app_name = "proctoring"

urlpatterns = [
    path("seans/", views.session, name="session"),
]
