"""
Who is who. A user's role is the Group they belong to:

    Operator  <  Station Leader  <  Administrator

Each role can do everything the role before it can. Administrators work at NCPOR HQ and see
every station; leaders and operators only ever see their own station.
"""
from stations.models import Station

ADMIN = "Administrator"
LEADER = "Station Leader"
OPERATOR = "Operator"
ROLES = [ADMIN, LEADER, OPERATOR]

# CSS class for the coloured avatar of each role
AVATAR_CLASS = {ADMIN: "role-hq_admin", LEADER: "role-station_leader", OPERATOR: "role-operator"}


def role_of(user):
    """The name of the user's role, or None (signed out, or no role yet)."""
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return ADMIN
    group_names = [group.name for group in user.groups.all()]
    for role in ROLES:                  # the highest role wins if someone is in two groups
        if role in group_names:
            return role
    return None


def is_admin(user):
    return role_of(user) == ADMIN


def at_least_leader(user):
    """Station Leader or Administrator: may add and change any record at their station."""
    return role_of(user) in (ADMIN, LEADER)


def at_least_operator(user):
    """Any of the three roles: may make the day-to-day entries."""
    return role_of(user) in (ADMIN, LEADER, OPERATOR)


def user_station(user):
    """The station a leader or operator belongs to (None for administrators)."""
    if not user.is_authenticated or not hasattr(user, "profile"):
        return None
    return user.profile.station


def my_stations(user):
    """Stations this user may see: all of them for administrators, otherwise just their own."""
    if is_admin(user):
        return Station.objects.all()
    station = user_station(user)
    if station is None:
        return Station.objects.none()
    return Station.objects.filter(pk=station.pk)


def only_my_station(user, records, station_field="station"):
    """
    Filter a queryset so non-administrators only get their own station's records.

    station_field is how the record reaches its station, for example "station" for a stock
    item or "member__station" for a medical check (through the member).
    """
    if is_admin(user):
        return records
    station = user_station(user)
    if station is None:
        return records.none()
    return records.filter(**{station_field: station})
