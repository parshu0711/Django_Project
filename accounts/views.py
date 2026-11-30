import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, User
from django.core.mail import send_mail
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.page import no_access, render_page, station_points
from stations.models import Station

from . import roles
from .demo import DEMO_USERNAMES
from .forms import ApproveForm, LoginForm, SignUpForm
from .models import Profile

log = logging.getLogger(__name__)


# ------------------------------------------------------------------ sign in / out
def login_view(request):
    if request.user.is_authenticated:
        return redirect("core:dashboard")

    error = None
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data["username"]
            password = form.cleaned_data["password"]
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)                 # Django stores the user id in the session
                response = redirect(safe_next(request.POST.get("next")))
                # a cookie remembers the username for the next visit (30 days)
                response.set_cookie("last_username", username, max_age=30 * 24 * 3600, httponly=True)
                return response
            error = login_error(username, password)
        else:
            error = "Incorrect username or password."
    else:
        # GET: show an empty form, with the username from the cookie filled in
        form = LoginForm(initial={"username": request.COOKIES.get("last_username", "")})

    return render_page(request, "accounts/login.html", {
        "form": form,
        "error": error,
        "next": request.GET.get("next") or request.POST.get("next", ""),
        "globe_points": station_points(Station.objects.all()),
    })


def login_error(username, password):
    """Why sign-in failed. Only a correct password reveals that an account is waiting for approval."""
    user = User.objects.filter(username__iexact=username).first()
    if user and not user.is_active and user.check_password(password):
        if hasattr(user, "profile") and user.profile.pending_approval:
            return "pending"
    return "Incorrect username or password."


def safe_next(next_url):
    """Only follow ?next= links inside this site (never to another website)."""
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        return next_url
    return reverse("core:dashboard")


@require_POST
def logout_view(request):
    logout(request)
    return redirect("core:landing")


# ---------------------------------------------------------------------- sign up
def signup(request):
    """Request an account. It stays switched off until an administrator approves it."""
    if request.user.is_authenticated:
        return redirect("core:dashboard")

    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = False                   # can't sign in yet
            user.save()
            user.groups.add(Group.objects.get(name=form.cleaned_data["role"]))
            Profile.objects.create(
                user=user, station=form.cleaned_data["station"],
                phone=form.cleaned_data["phone"], pending_approval=True,
            )
            tell_hq_about_request(request, user)
            messages.success(
                request,
                f"Thanks, {user.first_name}. Your request for {user.profile.station} has been sent to NCPOR HQ. "
                "You can sign in once it is approved.",
            )
            return redirect("accounts:login")
    else:
        form = SignUpForm()

    return render_page(request, "accounts/signup.html", {
        "form": form,
        "globe_points": station_points(Station.objects.all()),
    })


def tell_hq_about_request(request, user):
    admins = User.objects.filter(is_active=True, groups__name=roles.ADMIN).exclude(email="")
    superusers = User.objects.filter(is_active=True, is_superuser=True).exclude(email="")
    addresses = sorted(set([u.email for u in admins] + [u.email for u in superusers]))
    review_url = request.build_absolute_uri(reverse("accounts:requests"))
    body = (
        f"{user.get_full_name()} ({user.username}, {user.email}) asked for a PolarOps account.\n\n"
        f"Requested role:  {roles.role_of(user)}\n"
        f"Station:         {user.profile.station}\n\n"
        f"Review it here: {review_url}\n"
    )
    send_quietly(f"[PolarOps] Account request: {user.get_full_name()}", body, addresses)


def send_quietly(subject, body, addresses):
    """Send an email, but never break the page if the mail server is down."""
    if not addresses:
        return
    try:
        send_mail(subject, body, None, addresses)
    except Exception:
        log.exception("Could not send email: %s", subject)


# ------------------------------------------------------------- account requests (HQ)
@login_required
def account_requests(request):
    if not roles.is_admin(request.user):
        return no_access(request, "Only administrators at NCPOR HQ can review account requests.")
    pending = User.objects.filter(profile__pending_approval=True).select_related("profile__station")
    rows = []
    for user in pending.order_by("date_joined"):
        rows.append({"user": user, "requested_role": roles.role_of(user)})
    return render_page(request, "accounts/requests.html", {
        "rows": rows,
        "role_choices": [roles.LEADER, roles.OPERATOR],
        "stations": Station.objects.all(),
    })


@login_required
@require_POST
def approve_request(request, pk):
    if not roles.is_admin(request.user):
        return no_access(request, "Only administrators at NCPOR HQ can approve account requests.")
    user = get_object_or_404(User, pk=pk, profile__pending_approval=True)
    form = ApproveForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose a valid role and station before approving.")
        return redirect("accounts:requests")

    user.groups.clear()
    user.groups.add(Group.objects.get(name=form.cleaned_data["role"]))
    user.is_active = True
    user.save()
    user.profile.station = form.cleaned_data["station"]
    user.profile.pending_approval = False
    user.profile.save()

    login_url = request.build_absolute_uri(reverse("accounts:login"))
    body = (
        f"Hello {user.first_name},\n\nYour PolarOps account has been approved: "
        f"{form.cleaned_data['role']} at {user.profile.station}.\nSign in as '{user.username}' at {login_url}\n"
    )
    send_quietly("[PolarOps] Your account is ready", body, [user.email] if user.email else [])
    messages.success(request, f"Approved {user.get_full_name()} as {form.cleaned_data['role']} at {user.profile.station}.")
    return redirect("accounts:requests")


@login_required
@require_POST
def reject_request(request, pk):
    if not roles.is_admin(request.user):
        return no_access(request, "Only administrators at NCPOR HQ can reject account requests.")
    user = get_object_or_404(User, pk=pk, profile__pending_approval=True)   # only requests, never real accounts
    name = user.get_full_name() or user.username
    user.delete()
    messages.success(request, f"Rejected the account request from {name}.")
    return redirect("accounts:requests")


# ------------------------------------------------------------------- demo mode
@require_POST
def switch_account(request):
    """Demo mode only: sign in as one of the seeded demo accounts without a password."""
    if not settings.DEMO_MODE:
        raise Http404
    username = request.POST.get("username", "")
    if username not in DEMO_USERNAMES:
        return no_access(request, "Only the demo accounts can be switched to.")
    user = get_object_or_404(User, username=username, is_active=True)
    login(request, user)
    role = roles.role_of(user)
    station = roles.user_station(user)
    where = "all stations" if role == roles.ADMIN else (station.name if station else "no station")
    messages.success(request, f"You are now signed in as {user.get_full_name()}: {role}, {where}.")
    return redirect("core:dashboard")


# ----------------------------------------------------------------- roles & access
# (records, [(role, may add, may edit) for each of the three roles]) - the same rules the views check
ADMIN, LEADER, OPERATOR = roles.ADMIN, roles.LEADER, roles.OPERATOR
ACCESS_TABLE = [
    ("Research stations", [(ADMIN, True, True), (LEADER, False, False), (OPERATOR, False, False)]),
    ("Expeditions", [(ADMIN, True, True), (LEADER, False, False), (OPERATOR, False, False)]),
    ("Situation reports (SITREPs)", [(ADMIN, True, True), (LEADER, True, True), (OPERATOR, False, False)]),
    ("Crew members", [(ADMIN, True, True), (LEADER, True, True), (OPERATOR, False, False)]),
    ("Medical checks", [(ADMIN, True, True), (LEADER, True, True), (OPERATOR, False, False)]),
    ("Stock items (add / update counts)", [(ADMIN, True, True), (LEADER, True, True), (OPERATOR, False, True)]),
    ("Equipment (add / update status and service)", [(ADMIN, True, True), (LEADER, True, True), (OPERATOR, False, True)]),
    ("Incidents (report / update)", [(ADMIN, True, True), (LEADER, True, True), (OPERATOR, True, False)]),
    ("Weather readings", [(ADMIN, True, True), (LEADER, True, True), (OPERATOR, True, False)]),
    ("Power & fuel readings", [(ADMIN, True, True), (LEADER, True, True), (OPERATOR, True, False)]),
    ("Field logs", [(ADMIN, True, True), (LEADER, True, True), (OPERATOR, True, True)]),
]


@login_required
def roles_page(request):
    """A table explaining what each role may do."""
    return render_page(request, "accounts/roles.html", {"table": ACCESS_TABLE})
