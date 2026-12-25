from django.contrib import admin

from .models import AcademicYear, ClassRoom, Grade, SchoolProfile, Student, Term


@admin.register(SchoolProfile)
class SchoolProfileAdmin(admin.ModelAdmin):
    list_display = ["name", "phone", "email"]


class TermInline(admin.TabularInline):
    model = Term
    extra = 0


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ["name", "start_date", "end_date", "is_current"]
    inlines = [TermInline]


@admin.register(Term)
class TermAdmin(admin.ModelAdmin):
    list_display = ["__str__", "start_date", "end_date", "is_current"]
    list_filter = ["year"]


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ["name", "order"]
    list_editable = ["order"]


@admin.register(ClassRoom)
class ClassRoomAdmin(admin.ModelAdmin):
    list_display = ["__str__", "grade", "stream", "class_teacher"]
    list_filter = ["grade"]


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ["student_number", "first_name", "last_name", "classroom", "guardian_phone", "is_active"]
    list_filter = ["classroom", "is_active", "gender"]
    search_fields = ["student_number", "first_name", "last_name", "guardian_phone"]
