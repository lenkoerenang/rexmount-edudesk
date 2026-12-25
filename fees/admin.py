from django.contrib import admin

from .models import FeeItem, Payment


@admin.register(FeeItem)
class FeeItemAdmin(admin.ModelAdmin):
    list_display = ["grade", "term", "description", "amount"]
    list_filter = ["term", "grade"]
    list_editable = ["amount"]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["receipt_number", "paid_on", "student", "term", "method", "amount", "recorded_by"]
    list_filter = ["method", "term", "paid_on"]
    search_fields = ["receipt_number", "student__first_name", "student__last_name", "student__student_number", "reference"]
    readonly_fields = ["receipt_number", "recorded_by", "created_at"]

    def save_model(self, request, obj, form, change):
        if not obj.recorded_by_id:
            obj.recorded_by = request.user
        super().save_model(request, obj, form, change)
