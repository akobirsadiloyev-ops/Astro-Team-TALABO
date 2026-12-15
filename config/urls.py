from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "TALABO boshqaruvi"
admin.site.site_title = "TALABO"
admin.site.index_title = "Savol banki va ma'lumotlar"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("t/", include("skills.urls")),
    path("t/", include("jobs.student_urls")),
    path("t/", include("learning.urls")),
    path("b/", include("jobs.urls")),
    path("otm/", include("proctoring.urls")),
    path("", include("feedback.urls")),
]
