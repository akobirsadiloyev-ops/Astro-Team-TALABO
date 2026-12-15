from django.urls import path

from . import views

app_name = "skills"

urlpatterns = [
    path("test/<slug:skill_code>/", views.test, name="test"),
    path("test/<slug:skill_code>/tab/", views.tab_exit, name="tab_exit"),
    path("natija/<int:attempt_id>/", views.result, name="result"),
]
