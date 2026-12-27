from django.contrib import admin

from .models import Assessment, Homework, Mark, Subject, TeachingAssignment


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ["name", "code"]


@admin.register(TeachingAssignment)
class TeachingAssignmentAdmin(admin.ModelAdmin):
    list_display = ["teacher", "classroom", "subject"]
    list_filter = ["classroom", "subject"]


class MarkInline(admin.TabularInline):
    model = Mark
    extra = 0


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ["title", "subject", "classroom", "term", "max_mark", "date"]
    list_filter = ["term", "subject", "classroom"]
    inlines = [MarkInline]


@admin.register(Homework)
class HomeworkAdmin(admin.ModelAdmin):
    list_display = ["title", "subject", "classroom", "due_date", "parents_notified", "created_by"]
    list_filter = ["subject", "classroom"]
