from django.contrib import admin

from config.readonly_admin import ReadOnlyAdmin, ReadOnlyInline

from .models import AttemptQuestion, InterviewTurn, Question, Skill, SkillResult, TestAttempt
from .models import FreeRetest


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "scale", "is_active"]
    list_filter = ["scale", "is_active"]
    prepopulated_fields = {"code": ["name"]}


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    """Admin faqat savol bankini boshqaradi."""

    list_display = ["code", "skill", "level", "type", "time_limit", "is_active"]
    list_filter = ["skill", "level", "type", "is_active"]
    search_fields = ["code", "text"]


class AttemptQuestionInline(ReadOnlyInline):
    model = AttemptQuestion
    fields = ["order", "question", "shown_at", "answered_at", "answer", "score"]
    readonly_fields = fields


class InterviewTurnInline(ReadOnlyInline):
    model = InterviewTurn
    fields = ["order", "question", "answer", "score", "comment"]
    readonly_fields = fields


@admin.register(TestAttempt)
class TestAttemptAdmin(ReadOnlyAdmin):
    list_display = ["student", "skill", "status", "points", "level", "trust", "tab_exits", "session", "started_at"]
    list_filter = ["skill", "status"]
    search_fields = ["student__full_name"]
    inlines = [AttemptQuestionInline, InterviewTurnInline]


@admin.register(FreeRetest)
class FreeRetestAdmin(ReadOnlyAdmin):
    list_display = ["attempt", "lesson", "used_at"]


@admin.register(SkillResult)
class SkillResultAdmin(ReadOnlyAdmin):
    list_display = ["student", "skill", "level_label", "trust", "is_proctored", "updated_at"]
    list_filter = ["skill", "is_proctored"]
    search_fields = ["student__full_name"]

    @admin.display(description="daraja")
    def level_label(self, obj):
        return obj.level_label
