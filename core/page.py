"""
Small helpers used by the views of every app.

render_page() is Django's render() plus the values that base.html needs on every page:
the open-incident count for the bell, the signed-in user's role, the demo accounts and so on.
"""
import csv

from django.conf import settings
from django.contrib.auth.models import User
from django.http import HttpResponse
from django.shortcuts import render

from accounts import roles
from accounts.demo import DEMO_USERNAMES
from operations.models import Incident


def render_page(request, template_name, context=None, status=200):
    context = dict(context or {})
    user = request.user

    # values used by base.html and the charts
    context["GOOGLE_MAPS_API_KEY"] = settings.GOOGLE_MAPS_API_KEY
    context["ALERT_THRESHOLDS"] = {
        "wind_kmh": settings.POLAROPS_ALERTS["WIND_KMH"],
        "temp_c": settings.POLAROPS_ALERTS["TEMP_C"],
        "visibility_km": settings.POLAROPS_ALERTS["VISIBILITY_KM"],
        "fuel_pct": settings.POLAROPS_ALERTS["FUEL_PCT"],
        "battery_pct": settings.POLAROPS_ALERTS["BATTERY_PCT"],
    }

    # demo mode: the accounts you can switch to with one click
    context["DEMO_MODE"] = settings.DEMO_MODE
    if settings.DEMO_MODE:
        context["demo_accounts"] = demo_accounts()

    # the signed-in user's role and station
    if user.is_authenticated:
        role = roles.role_of(user)
        context["my_role"] = role
        context["my_avatar_class"] = roles.AVATAR_CLASS.get(role, "")
        context["my_station"] = roles.user_station(user)
        context["is_admin"] = roles.is_admin(user)
        context["at_least_leader"] = roles.at_least_leader(user)
        context["at_least_operator"] = roles.at_least_operator(user)

        open_incidents = Incident.objects.exclude(status=Incident.Status.RESOLVED)
        context["nav_open_incidents"] = roles.only_my_station(user, open_incidents).count()
        if roles.is_admin(user):
            context["nav_pending_signups"] = User.objects.filter(profile__pending_approval=True).count()

    return render(request, template_name, context, status=status)


def demo_accounts():
    """The seeded demo users that exist, in a fixed order, with what the menu shows for each."""
    accounts = []
    for username in DEMO_USERNAMES:
        user = User.objects.filter(username=username, is_active=True).first()
        if user is None:
            continue
        role = roles.role_of(user)
        station = roles.user_station(user)
        accounts.append({
            "pk": user.pk,
            "username": user.username,
            "name": user.get_full_name() or user.username,
            "initial": (user.first_name or user.username)[0].upper(),
            "role": role,
            "avatar_class": roles.AVATAR_CLASS.get(role, ""),
            "where": "All stations" if role == roles.ADMIN else (station.name if station else "No station"),
        })
    return accounts


def no_access(request, message):
    """The 403 page, telling the user why they can't do this."""
    return render_page(request, "403.html", {"message": message}, status=403)


def csv_response(filename, header, rows):
    """Send a table as a CSV file that opens in Excel."""
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
    writer = csv.writer(response)
    writer.writerow(header)
    for row in rows:
        # a cell starting with = + - @ would run as a formula in Excel, so it gets a ' in front
        # (negative numbers such as -12.5 are left alone)
        safe_row = []
        for value in row:
            text = "" if value is None else str(value)
            if text[:1] in ("=", "+", "-", "@") and not is_number(text):
                text = "'" + text
            safe_row.append(text)
        writer.writerow(safe_row)
    return response


def is_number(text):
    try:
        float(text)
        return True
    except ValueError:
        return False


def station_points(stations):
    """Public facts about stations for the globe drawing (name, code, position, status, year)."""
    points = []
    for s in stations:
        points.append({
            "name": s.name,
            "code": s.code,
            "lat": float(s.latitude),
            "lng": float(s.longitude),
            "status": s.status,
            "status_label": s.get_status_display(),
            "established": s.established,
        })
    return points
