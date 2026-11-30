from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse

from accounts.roles import at_least_leader, is_admin, my_stations, only_my_station, user_station
from core.page import csv_response, no_access, render_page

from .forms import ExpeditionForm, MedicalCheckForm, MemberForm
from .models import Expedition, MedicalCheck, Member

MEDICAL_IS_PRIVATE = "Medical checks are confidential: only station leaders and administrators can see them."


# --------------------------------------------------------------------- members
@login_required
def member_list(request):
    members = only_my_station(request.user, Member.objects.select_related("station", "expedition"))

    q = request.GET.get("q", "")
    if q:
        members = members.filter(
            Q(full_name__icontains=q) | Q(designation__icontains=q) | Q(organisation__icontains=q)
        )
    if request.GET.get("status"):
        members = members.filter(status=request.GET["status"])
    if request.GET.get("team"):
        members = members.filter(team=request.GET["team"])
    if request.GET.get("station") and is_admin(request.user):
        members = members.filter(station_id=request.GET["station"])

    if request.GET.get("export") == "csv":
        rows = [[m.full_name, m.station.name, m.expedition, m.designation, m.organisation, m.get_team_display(),
                 m.get_status_display(), m.blood_group] for m in members]
        return csv_response("expedition-members", ["Name", "Station", "Expedition", "Designation", "Organisation",
                                                   "Team", "Status", "Blood"], rows)

    return render_page(request, "personnel/member_list.html", {
        "title": "Expedition members",
        "page": Paginator(members, 25).get_page(request.GET.get("page")),
        "statuses": Member.Status.choices,
        "teams": Member.Team.choices,
        "stations": my_stations(request.user) if is_admin(request.user) else None,
        "add_url": reverse("personnel:member_create") if at_least_leader(request.user) else None,
        "can_edit": at_least_leader(request.user),
    })


@login_required
def member_detail(request, pk):
    member = get_object_or_404(only_my_station(request.user, Member.objects.all()), pk=pk)
    can_see_medical = at_least_leader(request.user)
    return render_page(request, "personnel/member_detail.html", {
        "member": member,
        "can_edit": at_least_leader(request.user),
        # medical checks are only shown to leaders and administrators
        "medical_checks": member.medical_checks.all() if can_see_medical else None,
    })


def limit_member_choices(request, form):
    """Leaders only pick their own station, and only link users who work there."""
    form.fields["station"].queryset = my_stations(request.user)
    if not is_admin(request.user):
        form.fields["user"].queryset = User.objects.filter(profile__station=user_station(request.user))


def member_form_page(request, form, title, editing=False):
    limit_member_choices(request, form)
    return render_page(request, "core/form.html", {
        "form": form, "title": title, "verbose_name": "expedition member",
        "list_url": reverse("personnel:member_list"), "editing": editing,
    })


@login_required
def member_create(request):
    if not at_least_leader(request.user):
        return no_access(request, "Operators can't add crew members. Ask your station leader.")

    if request.method == "POST":
        form = MemberForm(request.POST)
        limit_member_choices(request, form)
        if form.is_valid():
            member = form.save()
            messages.success(request, f"Expedition member “{member}” saved.")
            return redirect("personnel:member_detail", pk=member.pk)
    else:
        form = MemberForm(initial={"station": user_station(request.user)})
    return member_form_page(request, form, "New expedition member")


@login_required
def member_edit(request, pk):
    member = get_object_or_404(only_my_station(request.user, Member.objects.all()), pk=pk)
    if not at_least_leader(request.user):
        return no_access(request, "Operators can't change crew records. Ask your station leader.")

    if request.method == "POST":
        form = MemberForm(request.POST, instance=member)
        limit_member_choices(request, form)
        if form.is_valid():
            form.save()
            messages.success(request, f"Expedition member “{member}” saved.")
            return redirect("personnel:member_detail", pk=member.pk)
    else:
        form = MemberForm(instance=member)
    return member_form_page(request, form, f"Edit {member}", editing=True)


# ----------------------------------------------------------------- expeditions
@login_required
def expedition_list(request):
    expeditions = Expedition.objects.all()       # expeditions are not tied to one station
    q = request.GET.get("q", "")
    if q:
        expeditions = expeditions.filter(Q(code__icontains=q) | Q(name__icontains=q) | Q(leader__icontains=q))

    if request.GET.get("export") == "csv":
        rows = [[e.code, e.name, e.start_date, e.end_date, e.leader] for e in expeditions]
        return csv_response("expeditions", ["Code", "Name", "Start", "End", "Leader"], rows)

    return render_page(request, "personnel/expedition_list.html", {
        "title": "Expeditions",
        "page": Paginator(expeditions, 25).get_page(request.GET.get("page")),
        "add_url": reverse("personnel:expedition_create") if is_admin(request.user) else None,
        "can_edit": is_admin(request.user),
    })


@login_required
def expedition_detail(request, pk):
    expedition = get_object_or_404(Expedition, pk=pk)
    members = only_my_station(request.user, expedition.members.select_related("station"))
    return render_page(request, "personnel/expedition_detail.html", {
        "expedition": expedition,
        "members": members,
        "can_edit": is_admin(request.user),
    })


@login_required
def expedition_create(request):
    if not is_admin(request.user):
        return no_access(request, "Only administrators at NCPOR HQ can add expeditions.")
    if request.method == "POST":
        form = ExpeditionForm(request.POST)
        if form.is_valid():
            expedition = form.save()
            messages.success(request, f"Expedition “{expedition}” saved.")
            return redirect("personnel:expedition_detail", pk=expedition.pk)
    else:
        form = ExpeditionForm()
    return render_page(request, "core/form.html", {
        "form": form, "title": "New expedition", "verbose_name": "expedition",
        "list_url": reverse("personnel:expedition_list"),
    })


@login_required
def expedition_edit(request, pk):
    expedition = get_object_or_404(Expedition, pk=pk)
    if not is_admin(request.user):
        return no_access(request, "Only administrators at NCPOR HQ can change expeditions.")
    if request.method == "POST":
        form = ExpeditionForm(request.POST, instance=expedition)
        if form.is_valid():
            form.save()
            messages.success(request, f"Expedition “{expedition}” saved.")
            return redirect("personnel:expedition_detail", pk=expedition.pk)
    else:
        form = ExpeditionForm(instance=expedition)
    return render_page(request, "core/form.html", {
        "form": form, "title": f"Edit {expedition}", "verbose_name": "expedition",
        "list_url": reverse("personnel:expedition_list"), "editing": True,
    })


# -------------------------------------------------------------- medical checks
@login_required
def medical_list(request):
    if not at_least_leader(request.user):
        return no_access(request, MEDICAL_IS_PRIVATE)
    checks = only_my_station(
        request.user, MedicalCheck.objects.select_related("member__station", "examiner"), "member__station",
    )
    q = request.GET.get("q", "")
    if q:
        checks = checks.filter(Q(member__full_name__icontains=q) | Q(notes__icontains=q))
    if request.GET.get("fit") in ("yes", "no"):
        checks = checks.filter(fit_for_duty=(request.GET["fit"] == "yes"))
    if request.GET.get("station") and is_admin(request.user):
        checks = checks.filter(member__station_id=request.GET["station"])

    if request.GET.get("export") == "csv":
        rows = [[c.member, c.member.station.name, c.checked_on, c.blood_pressure, c.pulse, c.spo2, c.temperature_c,
                 "Yes" if c.fit_for_duty else "No", c.examiner] for c in checks]
        return csv_response("medical-checks", ["Member", "Station", "Date", "BP", "Pulse", "SpO2 %", "Temp °C",
                                               "Fit for duty", "Examiner"], rows)

    return render_page(request, "personnel/medical_list.html", {
        "title": "Medical checks",
        "page": Paginator(checks, 25).get_page(request.GET.get("page")),
        "stations": my_stations(request.user) if is_admin(request.user) else None,
        "add_url": reverse("personnel:medical_create"),
    })


@login_required
def medical_detail(request, pk):
    if not at_least_leader(request.user):
        return no_access(request, MEDICAL_IS_PRIVATE)
    checks = only_my_station(request.user, MedicalCheck.objects.all(), "member__station")
    check = get_object_or_404(checks, pk=pk)
    return render_page(request, "personnel/medical_detail.html", {"check": check})


def medical_form_page(request, form, title, editing=False):
    """Show the medical form, with only the user's own station's crew in the member dropdown."""
    form.fields["member"].queryset = only_my_station(request.user, Member.objects.all())
    return render_page(request, "core/form.html", {
        "form": form, "title": title, "verbose_name": "medical check",
        "list_url": reverse("personnel:medical_list"), "editing": editing,
    })


@login_required
def medical_create(request):
    if not at_least_leader(request.user):
        return no_access(request, MEDICAL_IS_PRIVATE)
    if request.method == "POST":
        form = MedicalCheckForm(request.POST)
        form.fields["member"].queryset = only_my_station(request.user, Member.objects.all())
        if form.is_valid():
            check = form.save(commit=False)
            check.examiner = request.user
            check.save()
            messages.success(request, f"Medical check “{check}” saved.")
            return redirect("personnel:medical_detail", pk=check.pk)
    else:
        form = MedicalCheckForm(initial={"member": request.GET.get("member")})
    return medical_form_page(request, form, "New medical check")


@login_required
def medical_edit(request, pk):
    if not at_least_leader(request.user):
        return no_access(request, MEDICAL_IS_PRIVATE)
    check = get_object_or_404(only_my_station(request.user, MedicalCheck.objects.all(), "member__station"), pk=pk)
    if request.method == "POST":
        form = MedicalCheckForm(request.POST, instance=check)
        form.fields["member"].queryset = only_my_station(request.user, Member.objects.all())
        if form.is_valid():
            form.save()
            messages.success(request, f"Medical check “{check}” saved.")
            return redirect("personnel:medical_detail", pk=check.pk)
    else:
        form = MedicalCheckForm(instance=check)
    return medical_form_page(request, form, f"Edit {check}", editing=True)
