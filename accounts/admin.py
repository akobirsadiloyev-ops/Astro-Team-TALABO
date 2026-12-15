from django.contrib import admin

from config.readonly_admin import ReadOnlyAdmin

from .models import Credential, Employer, Proctor, Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ["full_name", "region", "graduation_year", "is_demo", "created_at"]
    list_filter = ["is_demo", "region"]
    search_fields = ["full_name", "external_id"]


@admin.register(Employer)
class EmployerAdmin(admin.ModelAdmin):
    list_display = ["name", "stir", "region", "is_demo", "created_at"]
    list_filter = ["is_demo", "region"]
    search_fields = ["name", "stir"]


@admin.register(Proctor)
class ProctorAdmin(admin.ModelAdmin):
    list_display = ["full_name", "university"]
    search_fields = ["full_name", "university"]


@admin.register(Credential)
class CredentialAdmin(ReadOnlyAdmin):
    """Faqat o'qiladi. Parol xeshi ko'rsatilmaydi."""

    list_display = ["login", "role", "student", "employer", "created_at", "last_login_at"]
    list_filter = ["role"]
    search_fields = ["login"]
    exclude = ["password"]
