from django.contrib import admin

from config.readonly_admin import ReadOnlyAdmin

from .models import Feedback


@admin.register(Feedback)
class FeedbackAdmin(ReadOnlyAdmin):
    """Fikr faqat o'qiladi: qo'shib, o'zgartirib va o'chirib bo'lmaydi."""

    list_display = ["student", "attempt", "rating", "comment", "created_at"]
    list_filter = ["rating", "student__is_demo"]
    search_fields = ["comment"]
