from django.contrib import admin

from config.readonly_admin import ReadOnlyAdmin

from .models import Feedback


@admin.register(Feedback)
class FeedbackAdmin(ReadOnlyAdmin):
    list_display = ["student", "rating", "comment", "created_at"]
    list_filter = ["rating"]
