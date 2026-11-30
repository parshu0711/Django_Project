from django.contrib import admin

from .models import Equipment, Incident


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ("name", "station", "kind", "status", "last_serviced_on", "next_service_due")
    list_filter = ("station", "kind", "status")
    search_fields = ("name", "serial_number")


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ("title", "station", "category", "severity", "status", "reported_at", "auto_generated")
    list_filter = ("station", "category", "severity", "status", "auto_generated")
    search_fields = ("title", "description")
    date_hierarchy = "reported_at"
