from django.contrib import admin

from .models import AuditLog, Grievance, GrievanceEvent, Notification, WorkOrder


@admin.register(Grievance)
class GrievanceAdmin(admin.ModelAdmin):
    list_display = ("reference_no", "category", "status", "priority", "sensitive", "requires_human_review", "created_at")
    list_filter = ("status", "priority", "sensitive", "requires_human_review", "auto_resolved")
    search_fields = ("reference_no", "description")
    exclude = ("embedding",)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("timestamp", "actor", "action", "target", "model", "confidence")
    list_filter = ("actor", "action")
    search_fields = ("target", "reasoning")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register([GrievanceEvent, WorkOrder, Notification])
