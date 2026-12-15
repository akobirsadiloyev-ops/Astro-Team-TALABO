from django.contrib import admin

from config.readonly_admin import ReadOnlyAdmin

from .models import AuditLog, ProctorSession


@admin.register(ProctorSession)
class ProctorSessionAdmin(ReadOnlyAdmin):
    list_display = ["room", "proctor", "ip", "opened_at", "closed_at"]
    list_filter = ["proctor__university"]
    exclude = ["secret"]


@admin.register(AuditLog)
class AuditLogAdmin(ReadOnlyAdmin):
    list_display = ["created_at", "actor", "action", "object"]
    list_filter = ["action"]
    search_fields = ["actor", "object"]
    date_hierarchy = "created_at"
