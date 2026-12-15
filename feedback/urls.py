from django.urls import path

from . import views

app_name = "feedback"

urlpatterns = [
    path("t/natija/<int:attempt_id>/fikr/", views.submit, name="submit"),
]
