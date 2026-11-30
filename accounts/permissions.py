"""
Who may add or edit what: the one table every page, button and API endpoint reads.

Roles form a ladder (see User.rank): Operator (1) < Station Leader (2) < Administrator (3).
Each area, named by its url_base, needs a minimum rank to add records and another to edit them.
Station scoping is separate (core.mixins.StationScopedMixin): a leader or operator only ever
touches records of their own station, whatever this table allows.
"""
from .models import User

OPERATOR, LEADER, ADMIN = 1, 2, 3
RANK_ROLES = {OPERATOR: User.Role.OPERATOR, LEADER: User.Role.STATION_LEADER, ADMIN: User.Role.HQ_ADMIN}

# url_base: (title, minimum rank to add, minimum rank to edit)
RULES = {
    "stations:station": ("Research stations", ADMIN, ADMIN),
    "personnel:expedition": ("Expeditions", ADMIN, ADMIN),
    "stations:sitrep": ("Situation reports (SITREPs)", LEADER, LEADER),
    "personnel:member": ("Crew members", LEADER, LEADER),
    "personnel:medical": ("Medical checks", LEADER, LEADER),
    "inventory:item": ("Stock items", LEADER, LEADER),
    "inventory:shipment": ("Shipments", LEADER, LEADER),
    "operations:equipment": ("Equipment", LEADER, LEADER),
    "research:project": ("Research projects", LEADER, LEADER),
    "operations:incident": ("Incidents (report / update)", OPERATOR, LEADER),
    "inventory:movement": ("Stock movements", OPERATOR, LEADER),
    "telemetry:weather": ("Weather readings", OPERATOR, LEADER),
    "telemetry:power": ("Power & fuel readings", OPERATOR, LEADER),
    "operations:task": ("Maintenance tasks", OPERATOR, OPERATOR),
    "research:log": ("Field logs", OPERATOR, OPERATOR),
}


def _allowed(user, key, index):
    if not user or not user.is_authenticated or user.is_sensor:
        return False
    rule = RULES.get(key)
    if rule is None:            # unregistered area: closed until it is added to RULES
        return user.is_hq
    return user.rank >= rule[index]


def can_create(user, key):
    return _allowed(user, key, 1)


def can_edit(user, key):
    return _allowed(user, key, 2)


def required_role(key, action="add"):
    """The lowest role that may add (or edit) records in this area."""
    rule = RULES.get(key, ("", ADMIN, ADMIN))
    return RANK_ROLES[rule[1] if action == "add" else rule[2]]


def denied_message(user, key, action="add"):
    """e.g. "Operators can't add equipment. Ask your station leader." """
    title = RULES.get(key, ("these records",))[0].lower()
    needed = required_role(key, action)
    who = "an administrator at NCPOR HQ" if needed == User.Role.HQ_ADMIN else "your station leader"
    return f"{user.get_role_display()}s can't {action} {title}. Ask {who}."


def matrix():
    """Rows for the Roles & access page: one per area, with the roles that may add and edit."""
    roles = [(role, User.RANKS[role]) for role in User.HUMAN_ROLES]
    return [
        {
            "title": title,
            "cells": [{"role": role, "add": rank >= add, "edit": rank >= edit} for role, rank in roles],
        }
        for title, add, edit in RULES.values()
    ]
