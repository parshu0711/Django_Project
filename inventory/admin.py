from django.contrib import admin

from .models import Item


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("name", "station", "category", "quantity", "unit", "min_threshold", "is_low")
    list_filter = ("station", "category")
    search_fields = ("name",)

    @admin.display(boolean=True, description="Low stock")
    def is_low(self, obj):
        return obj.is_low
