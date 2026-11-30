"""
Rules that turn dangerous sensor readings into incidents automatically.

The views (and the sensor API) call check_weather(reading) or check_power(reading) right after
saving a new reading. Limits come from settings.POLAROPS_ALERTS (they can be set in .env).
"""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from operations.models import Incident
from operations.notify import email_incident


def limit(name):
    """One alert limit from settings, e.g. limit("WIND_KMH")."""
    return settings.POLAROPS_ALERTS[name]


def raise_alert(station, title, category, severity, description):
    """
    Open an automatic incident and email HQ - unless the same alert is already open for this
    station from the last few hours (so a blizzard doesn't create a new incident every 30 minutes).
    """
    since = timezone.now() - timedelta(hours=limit("DEDUPE_HOURS"))
    already_open = Incident.objects.filter(
        station=station, title=title, auto_generated=True, reported_at__gte=since,
    ).exclude(status=Incident.Status.RESOLVED).exists()
    if already_open:
        return None

    incident = Incident.objects.create(
        station=station, title=title, category=category, severity=severity,
        description=description, auto_generated=True,
    )
    email_incident(incident)
    return incident


def is_recent(reading):
    """
    Old readings arrive in a backlog after a satellite outage. They are stored, but the
    conditions they describe are over, so they must not raise alerts.
    """
    return reading.recorded_at >= timezone.now() - timedelta(hours=limit("DEDUPE_HOURS"))


def when(reading):
    return timezone.localtime(reading.recorded_at).strftime("%d %b %H:%M")


def check_weather(reading):
    """Blizzard, extreme cold and whiteout rules. Returns the incidents it opened."""
    if not is_recent(reading):
        return []
    opened = []

    wind_limit = limit("WIND_KMH")
    if reading.wind_speed_kmh >= wind_limit:
        if reading.wind_speed_kmh >= wind_limit * 1.5:
            severity = Incident.Severity.CRITICAL
        else:
            severity = Incident.Severity.HIGH
        opened.append(raise_alert(
            reading.station, "Blizzard / high-wind warning", Incident.Category.WEATHER, severity,
            f"Wind speed of {reading.wind_speed_kmh:.0f} km/h recorded at {when(reading)} "
            f"(limit {wind_limit:.0f} km/h). Suspend outdoor movement and field trips, secure loose equipment.",
        ))

    if reading.temperature_c <= limit("TEMP_C"):
        opened.append(raise_alert(
            reading.station, "Extreme cold warning", Incident.Category.WEATHER, Incident.Severity.HIGH,
            f"Air temperature {reading.temperature_c:.1f} °C at {when(reading)}. "
            "Limit outdoor exposure and check heating and fuel lines.",
        ))

    if reading.visibility_km is not None and reading.visibility_km < limit("VISIBILITY_KM"):
        opened.append(raise_alert(
            reading.station, "Whiteout conditions", Incident.Category.WEATHER, Incident.Severity.HIGH,
            f"Visibility dropped to {reading.visibility_km * 1000:.0f} m at {when(reading)}. "
            "No vehicle or helicopter movement.",
        ))

    return [incident for incident in opened if incident is not None]


def check_power(reading):
    """Low fuel and low battery rules. Returns the incidents it opened."""
    if not is_recent(reading):
        return []
    opened = []

    fuel_limit = limit("FUEL_PCT")
    if reading.fuel_level_pct <= fuel_limit:
        if reading.fuel_level_pct <= fuel_limit / 2:
            severity = Incident.Severity.CRITICAL
        else:
            severity = Incident.Severity.HIGH
        opened.append(raise_alert(
            reading.station, "Low fuel reserve", Incident.Category.EQUIPMENT, severity,
            f"Main fuel tank at {reading.fuel_level_pct:.0f}% ({when(reading)}). "
            "Review generator schedule and request a resupply.",
        ))

    if reading.battery_pct is not None and reading.battery_pct <= limit("BATTERY_PCT"):
        opened.append(raise_alert(
            reading.station, "Battery bank critically low", Incident.Category.EQUIPMENT, Incident.Severity.HIGH,
            f"Battery charge {reading.battery_pct:.0f}% at {when(reading)}. Check inverter and generator sync.",
        ))

    return [incident for incident in opened if incident is not None]
