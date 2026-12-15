from django.contrib import admin

from config.readonly_admin import ReadOnlyAdmin, ReadOnlyInline

from .models import LearningPlan, LessonProgress


class LessonProgressInline(ReadOnlyInline):
    model = LessonProgress
    fields = ["lesson", "score", "completed_at", "certificate_id", "generated_at"]
    readonly_fields = fields


@admin.register(LearningPlan)
class LearningPlanAdmin(ReadOnlyAdmin):
    """Reja, natija va sertifikatni faqat tizim yozadi: admin faqat ko'radi."""

    list_display = ["student", "skill", "from_level", "to_level", "source", "vacancy", "created_at"]
    list_filter = ["skill", "source"]
    search_fields = ["student__full_name", "title"]
    inlines = [LessonProgressInline]


@admin.register(LessonProgress)
class LessonProgressAdmin(ReadOnlyAdmin):
    list_display = ["plan", "lesson", "score", "completed_at", "certificate_id"]
    search_fields = ["certificate_id"]
