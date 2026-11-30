from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import F, Max
from django.utils import timezone

from accounts.roles import at_least_leader, at_least_operator, my_stations
from inventory.models import Item
from operations.models import Equipment, Incident
from personnel.models import Member
from research.models import FieldLog
from stations.models import Station
from telemetry.models import PowerReading, WeatherReading, time_ago

from .page import render_page, station_points

CHART_HOURS = 72          # the dashboard charts show three days
FEED_PAUSED_HOURS = 2     # sensors report every 30 min; two hours of silence means the feed has paused


def chart_time(reading):
    """Chart.js wants times as milliseconds since 1970."""
    return int(reading.recorded_at.timestamp() * 1000)


def feed_state(last_reading_at):
    """For the chart captions: when the newest reading arrived and whether the feed has gone quiet."""
    if last_reading_at is None:
        return {"last": None, "paused": False, "ago": "never"}
    paused = timezone.now() - last_reading_at > timedelta(hours=FEED_PAUSED_HOURS)
    return {"last": last_reading_at, "paused": paused, "ago": time_ago(last_reading_at)}


def greeting():
    hour = timezone.localtime().hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


# ---------------------------------------------------------------------- pages
def landing(request):
    """Public home page. Shows only public facts about the stations, never live operational data."""
    stations = Station.objects.all()
    active_count = stations.filter(status=Station.Status.ACTIVE).count()
    return render_page(request, "core/landing.html", {
        "stations": stations,
        "active_count": active_count,
        "map_points": station_points(stations),
    })


@login_required
def dashboard(request):
    stations = my_stations(request.user)
    present = [Member.Status.ON_STATION, Member.Status.ON_FIELD]

    # one card per station with its latest readings
    cards = []
    for st in stations:
        cards.append({
            "station": st,
            "weather": st.latest_weather,
            "power": st.latest_power,
            "sitrep": st.sitreps.first(),
            "crew": st.members.filter(status__in=present).count(),
            "open_incidents": st.incidents.exclude(status=Incident.Status.RESOLVED).count(),
        })

    open_incidents = Incident.objects.filter(station__in=stations).exclude(status=Incident.Status.RESOLVED)
    low_stock = Item.objects.filter(station__in=stations, quantity__lte=F("min_threshold"))
    a_week_ago = timezone.localdate() - timedelta(days=7)

    # the six counters along the top
    kpis = {
        "stations_active": stations.filter(status=Station.Status.ACTIVE).count(),
        "stations_total": stations.count(),
        "crew": Member.objects.filter(station__in=stations, status__in=present).count(),
        "in_transit": Member.objects.filter(station__in=stations, status=Member.Status.IN_TRANSIT).count(),
        "open_incidents": open_incidents.count(),
        "serious_incidents": open_incidents.filter(severity__in=["HIGH", "CRITICAL"]).count(),
        "low_stock": low_stock.count(),
        "faulty": Equipment.objects.filter(station__in=stations, status="FAULTY").count(),
        "in_maintenance": Equipment.objects.filter(station__in=stations, status="MAINTENANCE").count(),
        "field_logs_week": FieldLog.objects.filter(station__in=stations, log_date__gte=a_week_ago).count(),
    }

    # Charts show the 72 hours up to the newest stored reading (not up to "now"), so if the
    # satellite feed pauses the last known trend stays visible and the caption says how old it is.
    active = stations.filter(status=Station.Status.ACTIVE)
    weather_end = WeatherReading.objects.filter(station__in=active).aggregate(end=Max("recorded_at"))["end"]
    power_end = PowerReading.objects.filter(station__in=active).aggregate(end=Max("recorded_at"))["end"]
    weather_since = (weather_end or timezone.now()) - timedelta(hours=CHART_HOURS)
    power_since = (power_end or timezone.now()) - timedelta(hours=CHART_HOURS)

    temperature, wind, fuel = [], [], []
    for st in active:
        weather = st.weather_readings.filter(recorded_at__gte=weather_since).order_by("recorded_at")
        power = st.power_readings.filter(recorded_at__gte=power_since).order_by("recorded_at")
        temperature.append({"label": st.name, "points": [[chart_time(r), r.temperature_c] for r in weather]})
        wind.append({"label": st.name, "points": [[chart_time(r), r.wind_speed_kmh] for r in weather]})
        fuel.append({"label": st.name, "points": [[chart_time(r), r.fuel_level_pct] for r in power]})

    # markers for the station map
    map_points = []
    for card in cards:
        st = card["station"]
        map_points.append({
            "name": st.name, "code": st.code, "lat": float(st.latitude), "lng": float(st.longitude),
            "status": st.status, "status_label": st.get_status_display(), "url": st.get_absolute_url(),
            "crew": card["crew"], "incidents": card["open_incidents"],
            "temp": card["weather"].temperature_c if card["weather"] else None,
        })

    return render_page(request, "core/dashboard.html", {
        "cards": cards,
        "kpis": kpis,
        "recent_incidents": open_incidents.select_related("station")[:8],
        "low_stock_items": low_stock.select_related("station")[:8],
        "recent_logs": FieldLog.objects.filter(station__in=stations).select_related("station", "author")[:5],
        "chart_data": {"temperature": temperature, "wind": wind, "fuel": fuel},
        "weather_feed": feed_state(weather_end),
        "power_feed": feed_state(power_end),
        "map_points": map_points,
        "greeting": greeting(),
        "can_report": at_least_operator(request.user),
        "can_sitrep": at_least_leader(request.user),
    })


@login_required
def api_help(request):
    """How station gateways and scripts talk to the JSON API."""
    return render_page(request, "core/api_help.html", {"stations": my_stations(request.user)})
