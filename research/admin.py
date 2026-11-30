from django.contrib import admin

from .models import FieldLog


@admin.register(FieldLog)
class FieldLogAdmin(admin.ModelAdmin):
    list_display = ("log_date", "station", "location", "author")
    list_filter = ("station",)
    search_fields = ("activity", "data_collected", "location")
