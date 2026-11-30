from django.db.models import F

from core.mixins import CrudCreateView, CrudDetailView, CrudListView, CrudUpdateView

from .models import Item

# -------------------------------------------------------------------- items


class ItemBase:
    model = Item
    url_base = "inventory:item"


class ItemList(ItemBase, CrudListView):
    title = "Stock items"
    subtitle = "Fuel, food, medical and spare-part stores at each station"
    related = ("station",)
    columns = (
        ("Item", "name"), ("Station", "station.name"), ("Category", "category"), ("In stock", "quantity"),
        ("Unit", "unit"), ("Minimum", "min_threshold"), ("Stock", "stock_status"), ("Location", "storage_location"),
    )
    badge_fields = ("stock_status",)
    search_fields = ("name", "storage_location")
    filter_fields = ("category",)

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.GET.get("low"):
            qs = qs.filter(quantity__lte=F("min_threshold"))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.request.GET.get("low"):
            ctx["title"] = "Low-stock items"
        return ctx


class ItemCreate(ItemBase, CrudCreateView):
    fields = ["station", "name", "category", "unit", "quantity", "min_threshold", "storage_location"]


class ItemUpdate(ItemBase, CrudUpdateView):
    # stock is counted and updated here; the station is fixed so stock can't silently move elsewhere
    fields = ["name", "category", "unit", "quantity", "min_threshold", "storage_location"]


class ItemDetail(ItemBase, CrudDetailView):
    badge_fields = ("stock_status",)
