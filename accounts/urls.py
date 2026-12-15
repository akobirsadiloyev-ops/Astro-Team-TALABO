from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("", views.home, name="home"),
    path("demo/qayta-boshlash/", views.demo_restart, name="demo_restart"),
    path("t/kirish/", views.student_login, name="student_login"),
    path("t/profil/", views.student_profile, name="student_profile"),
    path("t/chiqish/", views.logout, {"role": "student"}, name="student_logout"),
    path("b/kirish/", views.employer_login, name="employer_login"),
    path("b/chiqish/", views.logout, {"role": "employer"}, name="employer_logout"),
    path("otm/kirish/", views.proctor_login, name="proctor_login"),
    path("otm/chiqish/", views.logout, {"role": "proctor"}, name="proctor_logout"),
    # Haqiqiy foydalanuvchi: demo kirish yonida.
    path("t/sinab-koraman/", views.student_try, name="student_try"),
    path("t/kirish/pin/", views.student_return, name="student_return"),
    path("b/royxatdan-otish/", views.employer_register, name="employer_register"),
    path("b/kirish/parol/", views.employer_password_login, name="employer_password_login"),
    path("holat/", views.status_page, name="status"),
    path("narxlar/", views.pricing_page, name="pricing"),
    path("t/rezyume/", views.student_resume, name="student_resume"),
    path("b/vakansiya/<int:vacancy_id>/rezyume/<int:student_id>/", views.candidate_resume, name="candidate_resume"),
]
