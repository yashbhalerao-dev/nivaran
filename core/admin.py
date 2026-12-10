from django.contrib import admin

from .models import Category, Department, HistoricalCase


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("department_id", "name", "mock_webhook_id", "is_real_contact")
    search_fields = ("name", "service_scope")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("category_id", "category", "subcategory", "department", "sla_days", "sensitive",
                    "identity_hiding", "auto_resolution_allowed", "default_priority")
    list_filter = ("sensitive", "identity_hiding", "auto_resolution_allowed", "default_priority")
    search_fields = ("category", "subcategory")


@admin.register(HistoricalCase)
class HistoricalCaseAdmin(admin.ModelAdmin):
    list_display = ("grievance_id", "category", "taluka", "status", "resolution_actor", "submission_date")
    list_filter = ("status", "resolution_actor", "sensitive", "category")
    search_fields = ("complaint_text", "grievance_id")
    exclude = ("embedding",)
