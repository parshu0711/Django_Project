from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone

from accounts.roles import at_least_leader, at_least_operator, is_admin, my_stations, only_my_station, user_station
from core.page import csv_response, no_access, render_page, station_points
from operations.models import Incident
from personnel.models import Member

from .forms import SitRepForm, StationForm
from .models import SitRep, Station


def chart_time(reading):
    """Chart.js wants times as milliseconds since 1970."""
    return int(reading.recorded_at.timestamp() * 1000)


# --------------------------------------------------------------------- stations
@login_required
def station_list(request):
    stations = my_stations(request.user)
    q = request.GET.get("q", "")
    if q:
        stations = stations.filter(Q(name__icontains=q) | Q(code__icontains=q) | Q(region__icontains=q))
    if request.GET.get("status"):
        stations = stations.filter(status=request.GET["status"])

    if request.GET.get("export") == "csv":
        rows = [[s.name, s.code, s.region, s.get_status_display(), s.established, s.capacity_winter,
                 s.capacity_summer] for s in stations]
        return csv_response("research-stations", ["Station", "Code", "Region", "Status", "Established",
                                                  "Winter capacity", "Summer capacity"], rows)

    return render_page(request, "stations/station_list.html", {
        "title": "Research stations",
        "page": Paginator(stations, 25).get_page(request.GET.get("page")),
        "statuses": Station.Status.choices,
        "add_url": reverse("stations:station_create") if is_admin(request.user) else None,
        "can_edit": is_admin(request.user),
    })


@login_required
def station_detail(request, pk):
    station = get_object_or_404(my_stations(request.user), pk=pk)

    # the last 7 days of readings for the four charts
    since = timezone.now() - timedelta(days=7)
    weather = station.weather_readings.filter(recorded_at__gte=since).order_by("recorded_at")
    power = station.power_readings.filter(recorded_at__gte=since).order_by("recorded_at")
    chart_data = {
        "temperature": [{"label": "Temperature", "points": [[chart_time(r), r.temperature_c] for r in weather]}],
        "wind": [{"label": "Wind speed", "points": [[chart_time(r), r.wind_speed_kmh] for r in weather]}],
        "power": [
            {"label": "Diesel generator", "points": [[chart_time(r), r.generator_kw] for r in power], "color": "#0d1117"},
            {"label": "Solar", "points": [[chart_time(r), r.solar_kw] for r in power], "color": "#d99a00"},
            {"label": "Wind turbine", "points": [[chart_time(r), r.wind_kw] for r in power], "color": "#2a5bff"},
        ],
        "fuel": [{"label": "Fuel tank", "points": [[chart_time(r), r.fuel_level_pct] for r in power], "color": "#ff5a1f"}],
    }

    return render_page(request, "stations/station_detail.html", {
        "station": station,
        "weather": station.latest_weather,
        "power": station.latest_power,
        "crew": station.members.filter(status__in=[Member.Status.ON_STATION, Member.Status.ON_FIELD])
                               .select_related("expedition"),
        "low_stock": station.items.filter(quantity__lte=F("min_threshold")),
        "equipment": station.equipment.all(),
        "faulty_count": station.equipment.filter(status="FAULTY").count(),
        "maintenance_count": station.equipment.filter(status="MAINTENANCE").count(),
        "incidents": station.incidents.exclude(status=Incident.Status.RESOLVED)[:10],
        "sitreps": station.sitreps.select_related("author")[:5],
        "field_logs": station.field_logs.all()[:4],
        "chart_data": chart_data,
        "globe_points": station_points([station]),
        "can_report": at_least_operator(request.user),
        "can_sitrep": at_least_leader(request.user),
        "can_edit": is_admin(request.user),
    })


def station_form_page(request, form, title, editing=False):
    return render_page(request, "core/form.html", {
        "form": form, "title": title, "verbose_name": "station",
        "list_url": reverse("stations:station_list"), "editing": editing,
    })


@login_required
def station_create(request):
    if not is_admin(request.user):
        return no_access(request, "Only administrators at NCPOR HQ can add stations.")
    if request.method == "POST":
        form = StationForm(request.POST)
        if form.is_valid():
            station = form.save()
            messages.success(request, f"Station “{station}” saved.")
            return redirect("stations:station_detail", pk=station.pk)
    else:
        form = StationForm()
    return station_form_page(request, form, "New station")


@login_required
def station_edit(request, pk):
    station = get_object_or_404(Station, pk=pk)
    if not is_admin(request.user):
        return no_access(request, "Only administrators at NCPOR HQ can change stations.")
    if request.method == "POST":
        form = StationForm(request.POST, instance=station)
        if form.is_valid():
            form.save()
            messages.success(request, f"Station “{station}” saved.")
            return redirect("stations:station_detail", pk=station.pk)
    else:
        form = StationForm(instance=station)
    return station_form_page(request, form, f"Edit {station}", editing=True)


# ------------------------------------------------------------ situation reports
@login_required
def sitrep_list(request):
    sitreps = only_my_station(request.user, SitRep.objects.select_related("station", "author"))
    q = request.GET.get("q", "")
    if q:
        sitreps = sitreps.filter(
            Q(activities__icontains=q) | Q(issues__icontains=q) | Q(requests_to_hq__icontains=q)
        )
    if request.GET.get("status"):
        sitreps = sitreps.filter(overall_status=request.GET["status"])
    if request.GET.get("station") and is_admin(request.user):
        sitreps = sitreps.filter(station_id=request.GET["station"])

    if request.GET.get("export") == "csv":
        rows = [[s, s.report_date, s.station.name, s.get_overall_status_display(), s.personnel_on_station,
                 s.weather_summary, s.author] for s in sitreps]
        return csv_response("situation-reports", ["Report", "Date", "Station", "Status", "Crew", "Weather",
                                                  "Author"], rows)

    return render_page(request, "stations/sitrep_list.html", {
        "title": "Situation reports",
        "page": Paginator(sitreps, 25).get_page(request.GET.get("page")),
        "statuses": SitRep.Status.choices,
        "stations": my_stations(request.user) if is_admin(request.user) else None,
        "add_url": reverse("stations:sitrep_create") if at_least_leader(request.user) else None,
        "can_edit": at_least_leader(request.user),
    })


@login_required
def sitrep_detail(request, pk):
    sitrep = get_object_or_404(only_my_station(request.user, SitRep.objects.all()), pk=pk)
    return render_page(request, "stations/sitrep_detail.html", {
        "sitrep": sitrep,
        "can_edit": at_least_leader(request.user),
    })


@login_required
def sitrep_create(request):
    if not at_least_leader(request.user):
        return no_access(request, "Operators can't file SITREPs. Ask your station leader.")
    if request.method == "POST":
        form = SitRepForm(request.POST)
        form.fields["station"].queryset = my_stations(request.user)
        if form.is_valid():
            sitrep = form.save(commit=False)
            sitrep.author = request.user
            sitrep.save()
            messages.success(request, f"Situation report “{sitrep}” saved.")
            return redirect("stations:sitrep_detail", pk=sitrep.pk)
    else:
        form = SitRepForm(initial={"station": request.GET.get("station") or user_station(request.user)})
        form.fields["station"].queryset = my_stations(request.user)
    return render_page(request, "core/form.html", {
        "form": form, "title": "New situation report", "verbose_name": "situation report",
        "list_url": reverse("stations:sitrep_list"),
    })


@login_required
def sitrep_edit(request, pk):
    sitrep = get_object_or_404(only_my_station(request.user, SitRep.objects.all()), pk=pk)
    if not at_least_leader(request.user):
        return no_access(request, "Operators can't change SITREPs. Ask your station leader.")
    if request.method == "POST":
        form = SitRepForm(request.POST, instance=sitrep)
        form.fields["station"].queryset = my_stations(request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f"Situation report “{sitrep}” saved.")
            return redirect("stations:sitrep_detail", pk=sitrep.pk)
    else:
        form = SitRepForm(instance=sitrep)
        form.fields["station"].queryset = my_stations(request.user)
    return render_page(request, "core/form.html", {
        "form": form, "title": f"Edit {sitrep}", "verbose_name": "situation report",
        "list_url": reverse("stations:sitrep_list"), "editing": True,
    })
