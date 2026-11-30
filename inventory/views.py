from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse

from accounts.roles import at_least_leader, at_least_operator, is_admin, my_stations, only_my_station, user_station
from core.page import csv_response, no_access, render_page

from .forms import ItemEditForm, ItemForm
from .models import Item


@login_required
def item_list(request):
    items = only_my_station(request.user, Item.objects.select_related("station"))

    # search and filters come from the query string (?q=...&category=...)
    q = request.GET.get("q", "")
    if q:
        items = items.filter(Q(name__icontains=q) | Q(storage_location__icontains=q))
    if request.GET.get("category"):
        items = items.filter(category=request.GET["category"])
    if request.GET.get("station") and is_admin(request.user):
        items = items.filter(station_id=request.GET["station"])
    low_only = bool(request.GET.get("low"))
    if low_only:
        items = items.filter(quantity__lte=F("min_threshold"))

    if request.GET.get("export") == "csv":
        rows = [[i.name, i.station.name, i.get_category_display(), i.quantity, i.unit, i.min_threshold,
                 i.stock_status, i.storage_location] for i in items]
        return csv_response("stock-items", ["Item", "Station", "Category", "In stock", "Unit", "Minimum",
                                            "Stock", "Location"], rows)

    return render_page(request, "inventory/item_list.html", {
        "title": "Low-stock items" if low_only else "Stock items",
        "page": Paginator(items, 25).get_page(request.GET.get("page")),
        "categories": Item.Category.choices,
        "stations": my_stations(request.user) if is_admin(request.user) else None,
        "add_url": reverse("inventory:item_create") if at_least_leader(request.user) else None,
        "can_edit": at_least_operator(request.user),
    })


@login_required
def item_detail(request, pk):
    item = get_object_or_404(only_my_station(request.user, Item.objects.all()), pk=pk)
    return render_page(request, "inventory/item_detail.html", {
        "item": item,
        "can_edit": at_least_operator(request.user),
    })


@login_required
def item_create(request):
    if not at_least_leader(request.user):
        return no_access(request, "Operators can't add stock items. Ask your station leader.")

    if request.method == "POST":
        form = ItemForm(request.POST)
        form.fields["station"].queryset = my_stations(request.user)   # own station only
        if form.is_valid():
            item = form.save()
            messages.success(request, f"Stock item “{item}” saved.")
            return redirect("inventory:item_detail", pk=item.pk)
    else:
        form = ItemForm(initial={"station": user_station(request.user)})
        form.fields["station"].queryset = my_stations(request.user)

    return render_page(request, "core/form.html", {
        "form": form, "title": "New stock item", "verbose_name": "stock item", "list_url": reverse("inventory:item_list"),
    })


@login_required
def item_edit(request, pk):
    item = get_object_or_404(only_my_station(request.user, Item.objects.all()), pk=pk)
    if not at_least_operator(request.user):
        return no_access(request, "You need a station role to update stock.")

    if request.method == "POST":
        form = ItemEditForm(request.POST, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, f"Stock item “{item}” saved.")
            return redirect("inventory:item_detail", pk=item.pk)
    else:
        form = ItemEditForm(instance=item)

    return render_page(request, "core/form.html", {
        "form": form, "title": f"Edit {item}", "verbose_name": "stock item", "list_url": reverse("inventory:item_list"),
        "editing": True,
    })
