from django.contrib import admin

from config.readonly_admin import ReadOnlyAdmin, ReadOnlyInline

from .models import Application, Vacancy, VacancyAnswer, VacancyQuestion, VacancyRequirement
from .offers import Offer


class VacancyRequirementInline(admin.TabularInline):
    model = VacancyRequirement
    extra = 0


class VacancyQuestionInline(admin.StackedInline):
    model = VacancyQuestion
    extra = 0
    max_num = 3


@admin.register(Vacancy)
class VacancyAdmin(admin.ModelAdmin):
    list_display = ["title", "employer", "region", "is_remote", "salary", "status", "created_at"]
    list_filter = ["status", "is_remote", "region"]
    search_fields = ["title", "employer__name"]
    inlines = [VacancyRequirementInline, VacancyQuestionInline]


class VacancyAnswerInline(ReadOnlyInline):
    model = VacancyAnswer
    fields = ["question", "answer", "score", "comment"]
    readonly_fields = fields


@admin.register(Application)
class ApplicationAdmin(ReadOnlyAdmin):
    list_display = ["student", "vacancy", "question_score", "created_at"]
    list_filter = ["vacancy"]
    inlines = [VacancyAnswerInline]


@admin.register(Offer)
class OfferAdmin(ReadOnlyAdmin):
    list_display = ["vacancy", "student", "status", "created_at", "responded_at"]
    list_filter = ["status"]
