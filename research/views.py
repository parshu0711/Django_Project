from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse

from accounts.roles import at_least_operator, is_admin, my_stations, only_my_station, user_station
from core.page import csv_response, no_access, render_page

from .forms import FieldLogForm
from .models import FieldLog


@login_required
def log_list(request):
    logs = only_my_station(request.user, FieldLog.objects.select_related("station", "author"))

    q = request.GET.get("q", "")
    if q:
        logs = logs.filter(Q(activity__icontains=q) | Q(data_collected__icontains=q) | Q(location__icontains=q))
    if request.GET.get("station") and is_admin(request.user):
        logs = logs.filter(station_id=request.GET["station"])

    if request.GET.get("export") == "csv":
        rows = [[log.log_date, log.station.name, log.location, log.activity, log.data_collected, log.author]
                for log in logs]
        return csv_response("field-logs", ["Date", "Station", "Location", "Activity", "Data collected", "Author"], rows)

    return render_page(request, "research/log_list.html", {
        "title": "Field logs",
        "page": Paginator(logs, 25).get_page(request.GET.get("page")),
        "stations": my_stations(request.user) if is_admin(request.user) else None,
        "add_url": reverse("research:log_create") if at_least_operator(request.user) else None,
        "can_edit": at_least_operator(request.user),
    })


@login_required
def log_detail(request, pk):
    log = get_object_or_404(only_my_station(request.user, FieldLog.objects.all()), pk=pk)
    return render_page(request, "research/log_detail.html", {
        "log": log,
        "can_edit": at_least_operator(request.user),
    })


@login_required
def log_create(request):
    if not at_least_operator(request.user):
        return no_access(request, "You need a station role to write field logs.")

    if request.method == "POST":
        form = FieldLogForm(request.POST)
        form.fields["station"].queryset = my_stations(request.user)
        if form.is_valid():
            log = form.save(commit=False)
            log.author = request.user           # the person writing the log
            log.save()
            messages.success(request, f"Field log “{log}” saved.")
            return redirect("research:log_detail", pk=log.pk)
    else:
        form = FieldLogForm(initial={"station": user_station(request.user)})
        form.fields["station"].queryset = my_stations(request.user)

    return render_page(request, "core/form.html", {
        "form": form, "title": "New field log", "verbose_name": "field log",
        "list_url": reverse("research:log_list"),
    })


@login_required
def log_edit(request, pk):
    log = get_object_or_404(only_my_station(request.user, FieldLog.objects.all()), pk=pk)
    if not at_least_operator(request.user):
        return no_access(request, "You need a station role to edit field logs.")

    if request.method == "POST":
        form = FieldLogForm(request.POST, instance=log)
        form.fields["station"].queryset = my_stations(request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f"Field log “{log}” saved.")
            return redirect("research:log_detail", pk=log.pk)
    else:
        form = FieldLogForm(instance=log)
        form.fields["station"].queryset = my_stations(request.user)

    return render_page(request, "core/form.html", {
        "form": form, "title": f"Edit {log}", "verbose_name": "field log",
        "list_url": reverse("research:log_list"), "editing": True,
    })
