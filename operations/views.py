from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse

from accounts.roles import at_least_leader, at_least_operator, is_admin, my_stations, only_my_station, user_station
from core.page import csv_response, no_access, render_page

from .forms import EquipmentForm, IncidentForm
from .models import Equipment, Incident
from .notify import email_incident, is_escalation


# ------------------------------------------------------------------- equipment
@login_required
def equipment_list(request):
    equipment = only_my_station(request.user, Equipment.objects.select_related("station"))

    q = request.GET.get("q", "")
    if q:
        equipment = equipment.filter(Q(name__icontains=q) | Q(serial_number__icontains=q) | Q(notes__icontains=q))
    if request.GET.get("kind"):
        equipment = equipment.filter(kind=request.GET["kind"])
    if request.GET.get("status"):
        equipment = equipment.filter(status=request.GET["status"])
    if request.GET.get("station") and is_admin(request.user):
        equipment = equipment.filter(station_id=request.GET["station"])

    if request.GET.get("export") == "csv":
        rows = [[e.name, e.station.name, e.get_kind_display(), e.get_status_display(), e.last_serviced_on,
                 e.next_service_due, e.service_state] for e in equipment]
        return csv_response("equipment", ["Equipment", "Station", "Type", "Status", "Last serviced",
                                          "Next service", "Service"], rows)

    return render_page(request, "operations/equipment_list.html", {
        "title": "Equipment & assets",
        "page": Paginator(equipment, 25).get_page(request.GET.get("page")),
        "kinds": Equipment.Kind.choices,
        "statuses": Equipment.Status.choices,
        "stations": my_stations(request.user) if is_admin(request.user) else None,
        "add_url": reverse("operations:equipment_create") if at_least_leader(request.user) else None,
        "can_edit": at_least_operator(request.user),
    })


@login_required
def equipment_detail(request, pk):
    item = get_object_or_404(only_my_station(request.user, Equipment.objects.all()), pk=pk)
    return render_page(request, "operations/equipment_detail.html", {
        "equipment": item,
        "can_edit": at_least_operator(request.user),
    })


@login_required
def equipment_create(request):
    if not at_least_leader(request.user):
        return no_access(request, "Operators can't add equipment. Ask your station leader.")

    if request.method == "POST":
        form = EquipmentForm(request.POST)
        form.fields["station"].queryset = my_stations(request.user)
        if form.is_valid():
            item = form.save()
            messages.success(request, f"Equipment “{item}” saved.")
            return redirect("operations:equipment_detail", pk=item.pk)
    else:
        form = EquipmentForm(initial={"station": user_station(request.user)})
        form.fields["station"].queryset = my_stations(request.user)

    return render_page(request, "core/form.html", {
        "form": form, "title": "New equipment", "verbose_name": "equipment",
        "list_url": reverse("operations:equipment_list"),
    })


@login_required
def equipment_edit(request, pk):
    item = get_object_or_404(only_my_station(request.user, Equipment.objects.all()), pk=pk)
    if not at_least_operator(request.user):
        return no_access(request, "You need a station role to update equipment.")

    if request.method == "POST":
        form = EquipmentForm(request.POST, instance=item)
        form.fields["station"].queryset = my_stations(request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f"Equipment “{item}” saved.")
            return redirect("operations:equipment_detail", pk=item.pk)
    else:
        form = EquipmentForm(instance=item)
        form.fields["station"].queryset = my_stations(request.user)

    return render_page(request, "core/form.html", {
        "form": form, "title": f"Edit {item}", "verbose_name": "equipment",
        "list_url": reverse("operations:equipment_list"), "editing": True,
    })


# ------------------------------------------------------------------- incidents
@login_required
def incident_list(request):
    incidents = only_my_station(request.user, Incident.objects.select_related("station", "reported_by"))

    q = request.GET.get("q", "")
    if q:
        incidents = incidents.filter(Q(title__icontains=q) | Q(description__icontains=q))
    if request.GET.get("open"):
        incidents = incidents.exclude(status=Incident.Status.RESOLVED)
    if request.GET.get("severity"):
        incidents = incidents.filter(severity=request.GET["severity"])
    if request.GET.get("status"):
        incidents = incidents.filter(status=request.GET["status"])
    if request.GET.get("category"):
        incidents = incidents.filter(category=request.GET["category"])
    if request.GET.get("station") and is_admin(request.user):
        incidents = incidents.filter(station_id=request.GET["station"])

    if request.GET.get("export") == "csv":
        rows = [[i.title, i.station.name, i.get_category_display(), i.get_severity_display(), i.get_status_display(),
                 i.reported_at, "Yes" if i.auto_generated else "No", i.reported_by] for i in incidents]
        return csv_response("incidents", ["Incident", "Station", "Category", "Severity", "Status", "Reported",
                                          "Auto", "Reported by"], rows)

    return render_page(request, "operations/incident_list.html", {
        "title": "Incidents & alerts",
        "page": Paginator(incidents, 25).get_page(request.GET.get("page")),
        "severities": Incident.Severity.choices,
        "statuses": Incident.Status.choices,
        "categories": Incident.Category.choices,
        "stations": my_stations(request.user) if is_admin(request.user) else None,
        "add_url": reverse("operations:incident_create") if at_least_operator(request.user) else None,
        "can_edit": at_least_leader(request.user),
    })


@login_required
def incident_detail(request, pk):
    incident = get_object_or_404(only_my_station(request.user, Incident.objects.all()), pk=pk)
    return render_page(request, "operations/incident_detail.html", {
        "incident": incident,
        "can_edit": at_least_leader(request.user),
    })


def only_hq_acknowledges(request, form, old_status):
    """Station staff can open and resolve incidents, but only HQ can mark one as acknowledged."""
    new_status = form.cleaned_data["status"]
    if new_status == Incident.Status.ACKNOWLEDGED and old_status != new_status and not is_admin(request.user):
        form.add_error("status", "Only HQ can acknowledge an incident. Leave it open, or mark it resolved.")
        return False
    return True


@login_required
def incident_create(request):
    if not at_least_operator(request.user):
        return no_access(request, "You need a station role to report incidents.")

    if request.method == "POST":
        form = IncidentForm(request.POST)
        form.fields["station"].queryset = my_stations(request.user)
        if form.is_valid() and only_hq_acknowledges(request, form, old_status=None):
            incident = form.save(commit=False)
            incident.reported_by = request.user
            incident.save()
            if incident.is_serious:
                email_incident(incident)          # HIGH or CRITICAL: tell HQ and the station leader
            messages.success(request, f"Incident “{incident}” saved.")
            return redirect("operations:incident_detail", pk=incident.pk)
    else:
        form = IncidentForm(initial={
            "station": request.GET.get("station") or user_station(request.user),
            "title": request.GET.get("title", ""),
        })
        form.fields["station"].queryset = my_stations(request.user)

    return render_page(request, "core/form.html", {
        "form": form, "title": "Report an incident", "verbose_name": "incident / alert",
        "list_url": reverse("operations:incident_list"),
    })


@login_required
def incident_edit(request, pk):
    incident = get_object_or_404(only_my_station(request.user, Incident.objects.all()), pk=pk)
    if not at_least_leader(request.user):
        return no_access(request, "Operators can't update incidents. Ask your station leader.")

    # remember these before the form changes the incident
    old_severity = incident.severity
    old_status = incident.status

    if request.method == "POST":
        form = IncidentForm(request.POST, instance=incident)
        form.fields["station"].queryset = my_stations(request.user)
        if form.is_valid() and only_hq_acknowledges(request, form, old_status):
            incident = form.save()
            if is_escalation(old_severity, incident.severity):
                email_incident(incident, escalated_from=old_severity)
            messages.success(request, f"Incident “{incident}” saved.")
            return redirect("operations:incident_detail", pk=incident.pk)
    else:
        form = IncidentForm(instance=incident)
        form.fields["station"].queryset = my_stations(request.user)

    return render_page(request, "core/form.html", {
        "form": form, "title": f"Edit {incident}", "verbose_name": "incident / alert",
        "list_url": reverse("operations:incident_list"), "editing": True,
    })
