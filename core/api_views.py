"""
The JSON API: plain Django views that return JsonResponse.

* Sensor gateways upload readings to /api/weather/ and /api/power/ with their station's API key
  in an "X-API-Key" header. Those two views are @csrf_exempt because a sensor is a machine, not a
  browser with a CSRF cookie - the API key is what proves who is sending.
* Everything else (reading lists, incidents, stock, /api/live/) is for signed-in users of the
  website, uses their normal session, and keeps Django's CSRF protection.
"""
import json

from django.db.models import F
from django.forms.models import model_to_dict
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt

from accounts.roles import at_least_leader, at_least_operator, is_admin, my_stations, only_my_station
from inventory.models import Item
from operations.forms import IncidentForm
from operations.models import Incident
from operations.notify import email_incident, is_escalation
from stations.models import Station
from telemetry.alerts import check_power, check_weather
from telemetry.forms import PowerReadingForm, WeatherReadingForm
from telemetry.models import PowerReading, WeatherReading

PAGE_SIZE = 50


# ------------------------------------------------------------------ helpers
def error(message, status):
    return JsonResponse({"error": message}, status=status)


def read_json(request):
    """The request body as Python data, or None if it isn't valid JSON."""
    try:
        return json.loads(request.body or b"null")
    except ValueError:
        return None


def filter_station_and_since(request, records):
    """Optional ?station=MAI and ?since=2026-11-19T00:00:00Z filters. Returns (records, error message)."""
    code = request.GET.get("station")
    if code:
        records = records.filter(station__code__iexact=code)
    since_text = request.GET.get("since")
    if since_text:
        try:
            since = parse_datetime(since_text)
        except ValueError:
            since = None
        if since is None:
            return records, "Use an ISO 8601 date-time for since, for example 2026-11-19T00:00:00Z."
        if timezone.is_naive(since):
            since = timezone.make_aware(since)
        records = records.filter(recorded_at__gte=since)
    return records, None


def one_page(request, rows):
    """Newest first, PAGE_SIZE rows per page: {"count": total, "page": n, "results": [...]}."""
    try:
        page = max(int(request.GET.get("page", 1)), 1)
    except ValueError:
        page = 1
    start = (page - 1) * PAGE_SIZE
    return {"count": len(rows), "page": page, "results": rows[start:start + PAGE_SIZE]}


def weather_dict(r):
    return {
        "id": r.pk, "station": r.station.code, "recorded_at": r.recorded_at, "temperature_c": r.temperature_c,
        "wind_speed_kmh": r.wind_speed_kmh, "wind_direction_deg": r.wind_direction_deg,
        "pressure_hpa": r.pressure_hpa, "humidity_pct": r.humidity_pct, "visibility_km": r.visibility_km,
        "source": r.source,
    }


def power_dict(r):
    return {
        "id": r.pk, "station": r.station.code, "recorded_at": r.recorded_at, "generator_kw": r.generator_kw,
        "solar_kw": r.solar_kw, "wind_kw": r.wind_kw, "load_kw": r.load_kw, "renewable_pct": r.renewable_pct,
        "fuel_level_pct": r.fuel_level_pct, "battery_pct": r.battery_pct,
    }


def incident_dict(i):
    return {
        "id": i.pk, "station": i.station.code, "title": i.title, "category": i.category, "severity": i.severity,
        "status": i.status, "description": i.description, "action_taken": i.action_taken,
        "reported_at": i.reported_at, "resolved_at": i.resolved_at, "auto_generated": i.auto_generated,
        "reported_by": i.reported_by.username if i.reported_by else None,
    }


# --------------------------------------------------------------- uploads
def upload_readings(request, model, form_class, to_dict, check_alerts, defaults):
    """
    Shared code for /api/weather/ and /api/power/ uploads.

    The body is one reading {...} or a list of readings [{...}, {...}]. A reading that is already
    stored (same station and time) is skipped, so a gateway can safely send its whole buffer again
    after the satellite link drops. `defaults` fills in fields a sensor may leave out.
    """
    station = Station.objects.filter(api_key=request.headers.get("X-API-Key", "")).first()
    if station is None:
        return error("Send your station's API key in the X-API-Key header.", 401)

    body = read_json(request)
    if body is None:
        return error("The body must be JSON.", 400)
    single = isinstance(body, dict)
    rows = [body] if single else body
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        return error("Send one reading {...} or a list of readings [...].", 400)

    created, skipped, errors = [], 0, []
    for number, row in enumerate(rows):
        code = row.get("station", station.code)
        if str(code).upper() != station.code:
            errors.append({"row": number, "station": "This API key can only send data for " + station.code + "."})
            continue

        data = dict(defaults)                              # start from the defaults ...
        data.update(row)                                   # ... and use what the sensor sent
        data["station"] = station.pk                       # the form wants the station's id
        data.setdefault("recorded_at", timezone.now().isoformat())
        form = form_class(data)
        if not form.is_valid():
            # the same station + time already stored: skip it instead of failing
            existing = model.objects.filter(station=station, recorded_at=form.cleaned_data.get("recorded_at")).first()
            if existing:
                skipped += 1
                if single:
                    return JsonResponse(to_dict(existing), status=200)
                continue
            errors.append({"row": number, "errors": form.errors})
            continue

        reading = form.save()
        check_alerts(reading)                              # may open an incident and email HQ
        created.append(reading)

    if errors:
        return JsonResponse({"errors": errors, "created": len(created), "skipped": skipped}, status=400)
    if single:
        return JsonResponse(to_dict(created[0]), status=201)
    return JsonResponse({
        "created": len(created), "skipped": skipped, "results": [to_dict(r) for r in created],
    }, status=201)


def list_readings(request, model, to_dict):
    if not request.user.is_authenticated:
        return error("Sign in first.", 401)
    readings = only_my_station(request.user, model.objects.select_related("station"))
    readings, problem = filter_station_and_since(request, readings)
    if problem:
        return error(problem, 400)
    return JsonResponse(one_page(request, [to_dict(r) for r in readings]))


@csrf_exempt
def weather(request):
    if request.method == "POST":
        return upload_readings(request, WeatherReading, WeatherReadingForm, weather_dict, check_weather,
                               defaults={"source": "AWS"})
    if request.method == "GET":
        return list_readings(request, WeatherReading, weather_dict)
    return error("Use GET or POST.", 405)


@csrf_exempt
def power(request):
    if request.method == "POST":
        return upload_readings(request, PowerReading, PowerReadingForm, power_dict, check_power,
                               defaults={"generator_kw": 0, "solar_kw": 0, "wind_kw": 0, "load_kw": 0})
    if request.method == "GET":
        return list_readings(request, PowerReading, power_dict)
    return error("Use GET or POST.", 405)


# ----------------------------------------------------------- website users
def stations(request):
    if not request.user.is_authenticated:
        return error("Sign in first.", 401)
    rows = []
    for s in my_stations(request.user):
        rows.append({
            "id": s.pk, "name": s.name, "code": s.code, "status": s.status, "region": s.region,
            "latitude": float(s.latitude), "longitude": float(s.longitude), "established": s.established,
        })
    return JsonResponse({"count": len(rows), "results": rows})


def inventory(request):
    if not request.user.is_authenticated:
        return error("Sign in first.", 401)
    items = only_my_station(request.user, Item.objects.select_related("station"))
    if request.GET.get("station"):
        items = items.filter(station__code__iexact=request.GET["station"])
    if request.GET.get("low"):
        items = items.filter(quantity__lte=F("min_threshold"))
    rows = []
    for i in items:
        rows.append({
            "id": i.pk, "station": i.station.code, "name": i.name, "category": i.category, "unit": i.unit,
            "quantity": float(i.quantity), "min_threshold": float(i.min_threshold), "is_low": i.is_low,
        })
    return JsonResponse(one_page(request, rows))


def incidents(request):
    """GET: list incidents (?open=1 for unresolved only). POST: report one (any station role)."""
    if not request.user.is_authenticated:
        return error("Sign in first.", 401)

    if request.method == "GET":
        records = only_my_station(request.user, Incident.objects.select_related("station", "reported_by"))
        if request.GET.get("open"):
            records = records.exclude(status=Incident.Status.RESOLVED)
        if request.GET.get("station"):
            records = records.filter(station__code__iexact=request.GET["station"])
        return JsonResponse(one_page(request, [incident_dict(i) for i in records]))

    if request.method == "POST":
        if not at_least_operator(request.user):
            return error("You need a station role to report incidents.", 403)
        body = read_json(request)
        if not isinstance(body, dict):
            return error("Send the incident as a JSON object.", 400)
        station = my_stations(request.user).filter(code__iexact=body.get("station", "")).first()
        if station is None:
            return error("You can only report incidents for your own station.", 400)
        data = {
            "station": station.pk, "title": body.get("title", ""), "description": body.get("description", ""),
            "category": body.get("category", "OTHER"), "severity": body.get("severity", "MEDIUM"),
            "status": "OPEN", "reported_at": timezone.now().isoformat(), "action_taken": "",
        }
        form = IncidentForm(data)
        if not form.is_valid():
            return JsonResponse({"errors": form.errors}, status=400)
        incident = form.save(commit=False)
        incident.reported_by = request.user
        incident.save()
        if incident.is_serious:
            email_incident(incident)
        return JsonResponse(incident_dict(incident), status=201)

    return error("Use GET or POST.", 405)


def incident(request, pk):
    """GET one incident, or PATCH it (station leaders; only HQ may acknowledge)."""
    if not request.user.is_authenticated:
        return error("Sign in first.", 401)
    record = only_my_station(request.user, Incident.objects.all()).filter(pk=pk).first()
    if record is None:
        return error("Not found.", 404)

    if request.method == "GET":
        return JsonResponse(incident_dict(record))

    if request.method == "PATCH":
        if not at_least_leader(request.user):
            return error("Operators can't update incidents. Ask your station leader.", 403)
        body = read_json(request)
        if not isinstance(body, dict):
            return error("Send the changes as a JSON object.", 400)
        if body.get("status") == "ACKNOWLEDGED" and record.status != "ACKNOWLEDGED" and not is_admin(request.user):
            return error("Only HQ can acknowledge an incident.", 400)

        old_severity = record.severity
        data = model_to_dict(record)                       # the current values ...
        data["reported_at"] = record.reported_at.isoformat()
        for field in ("status", "severity", "action_taken", "title", "description", "category"):
            if field in body:
                data[field] = body[field]                  # ... with the changes on top
        form = IncidentForm(data, instance=record)
        if not form.is_valid():
            return JsonResponse({"errors": form.errors}, status=400)
        record = form.save()
        if is_escalation(old_severity, record.severity):
            email_incident(record, escalated_from=old_severity)
        return JsonResponse(incident_dict(record))

    return error("Use GET or PATCH.", 405)


def live(request):
    """Latest reading per station - the dashboard asks for this every minute to refresh its numbers."""
    if not request.user.is_authenticated:
        return error("Sign in first.", 401)
    rows = []
    for st in my_stations(request.user):
        w = st.latest_weather
        p = st.latest_power
        rows.append({
            "id": st.pk, "code": st.code, "name": st.name,
            "weather": {
                "recorded_at": w.recorded_at, "temperature_c": w.temperature_c, "wind_speed_kmh": w.wind_speed_kmh,
                "pressure_hpa": w.pressure_hpa, "visibility_km": w.visibility_km,
            } if w else None,
            "power": {
                "recorded_at": p.recorded_at, "fuel_level_pct": p.fuel_level_pct, "load_kw": p.load_kw,
                "renewable_pct": p.renewable_pct, "battery_pct": p.battery_pct,
            } if p else None,
            "open_incidents": st.incidents.exclude(status=Incident.Status.RESOLVED).count(),
        })
    return JsonResponse({"generated_at": timezone.now(), "stations": rows})
