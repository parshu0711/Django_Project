from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone

from accounts.roles import at_least_operator, is_admin, my_stations, only_my_station, user_station
from core.page import csv_response, no_access, render_page

from .alerts import check_power, check_weather
from .forms import PowerReadingForm, WeatherReadingForm
from .models import PowerReading, WeatherReading


@login_required
def weather_list(request):
    readings = only_my_station(request.user, WeatherReading.objects.select_related("station"))
    if request.GET.get("source"):
        readings = readings.filter(source=request.GET["source"])
    if request.GET.get("station") and is_admin(request.user):
        readings = readings.filter(station_id=request.GET["station"])

    if request.GET.get("export") == "csv":
        rows = [[r.recorded_at, r.station.name, r.temperature_c, r.wind_speed_kmh, r.wind_direction_deg,
                 r.pressure_hpa, r.humidity_pct, r.visibility_km, r.get_source_display()] for r in readings]
        return csv_response("weather-readings", ["Recorded", "Station", "Temp °C", "Wind km/h", "Dir °",
                                                 "Pressure hPa", "Humidity %", "Visibility km", "Source"], rows)

    return render_page(request, "telemetry/weather_list.html", {
        "title": "Weather readings",
        "page": Paginator(readings, 50).get_page(request.GET.get("page")),
        "sources": WeatherReading.Source.choices,
        "stations": my_stations(request.user) if is_admin(request.user) else None,
        "add_url": reverse("telemetry:weather_create") if at_least_operator(request.user) else None,
    })


@login_required
def weather_create(request):
    if not at_least_operator(request.user):
        return no_access(request, "You need a station role to log readings.")

    if request.method == "POST":
        form = WeatherReadingForm(request.POST)
        form.fields["station"].queryset = my_stations(request.user)
        if form.is_valid():
            reading = form.save()
            check_weather(reading)          # blizzard / cold / whiteout alerts
            messages.success(request, f"Weather reading “{reading}” saved.")
            return redirect("telemetry:weather_list")
    else:
        form = WeatherReadingForm(initial={
            "station": user_station(request.user),
            "source": WeatherReading.Source.MANUAL,
            "recorded_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
        })
        form.fields["station"].queryset = my_stations(request.user)

    return render_page(request, "core/form.html", {
        "form": form, "title": "Log a manual weather observation", "verbose_name": "weather reading",
        "list_url": reverse("telemetry:weather_list"),
    })


@login_required
def power_list(request):
    readings = only_my_station(request.user, PowerReading.objects.select_related("station"))
    if request.GET.get("station") and is_admin(request.user):
        readings = readings.filter(station_id=request.GET["station"])

    if request.GET.get("export") == "csv":
        rows = [[r.recorded_at, r.station.name, r.generator_kw, r.solar_kw, r.wind_kw, r.load_kw,
                 r.renewable_pct, r.fuel_level_pct, r.battery_pct] for r in readings]
        return csv_response("power-readings", ["Recorded", "Station", "Generator kW", "Solar kW", "Wind kW",
                                               "Load kW", "Renewable %", "Fuel %", "Battery %"], rows)

    return render_page(request, "telemetry/power_list.html", {
        "title": "Power & fuel readings",
        "page": Paginator(readings, 50).get_page(request.GET.get("page")),
        "stations": my_stations(request.user) if is_admin(request.user) else None,
        "add_url": reverse("telemetry:power_create") if at_least_operator(request.user) else None,
    })


@login_required
def power_create(request):
    if not at_least_operator(request.user):
        return no_access(request, "You need a station role to log readings.")

    if request.method == "POST":
        form = PowerReadingForm(request.POST)
        form.fields["station"].queryset = my_stations(request.user)
        if form.is_valid():
            reading = form.save()
            check_power(reading)            # low fuel / low battery alerts
            messages.success(request, f"Power reading “{reading}” saved.")
            return redirect("telemetry:power_list")
    else:
        form = PowerReadingForm(initial={
            "station": user_station(request.user),
            "recorded_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
        })
        form.fields["station"].queryset = my_stations(request.user)

    return render_page(request, "core/form.html", {
        "form": form, "title": "Log a power reading", "verbose_name": "power reading",
        "list_url": reverse("telemetry:power_list"),
    })
