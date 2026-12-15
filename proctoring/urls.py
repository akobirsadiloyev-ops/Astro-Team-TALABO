from django.urls import path

from . import views

app_name = "proctoring"

urlpatterns = [
    path("seans/", views.session, name="session"),
    path("seans/jonli/", views.session_live, name="session_live"),
]
