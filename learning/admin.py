from django.contrib import admin

from config.readonly_admin import ReadOnlyAdmin

from .models import LearningPlan, LessonProgress


@admin.register(LearningPlan)
class LearningPlanAdmin(admin.ModelAdmin):
    list_display = ["student", "skill", "from_level", "to_level", "vacancy", "created_at"]
    list_filter = ["skill"]


@admin.register(LessonProgress)
class LessonProgressAdmin(ReadOnlyAdmin):
    list_display = ["plan", "lesson", "score", "completed_at", "certificate_id"]
    search_fields = ["certificate_id"]
