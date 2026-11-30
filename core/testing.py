"""
Test data shared by every app's tests.py.

PolarTestCase builds a small world once per test class: three stations, one user per role,
and a few records at Maitri (MAI) and Bharati (BHA), so tests can check that each station only
sees its own data.
"""
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import TestCase

from accounts.models import Profile
from inventory.models import Item
from operations.models import Equipment, Incident
from personnel.models import Expedition, Member
from research.models import FieldLog
from stations.models import Station

PASSWORD = "Test-Pass-2026!"


def make_user(username, role=None, station=None, email="", superuser=False):
    """Create a user, put them in their role's Group and give them a Profile with their station."""
    user = User.objects.create_user(username=username, password=PASSWORD, email=email,
                                    first_name=username.title())
    if superuser:
        user.is_staff = True
        user.is_superuser = True
        user.save()
    if role:
        user.groups.add(Group.objects.get(name=role))
    Profile.objects.create(user=user, station=station)
    return user


class PolarTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        for role in ("Administrator", "Station Leader", "Operator"):
            Group.objects.create(name=role)

        cls.mai = Station.objects.create(name="Maitri", code="MAI", latitude=Decimal("-70.77"),
                                         longitude=Decimal("11.73"), established=1989)
        cls.bha = Station.objects.create(name="Bharati", code="BHA", latitude=Decimal("-69.41"),
                                         longitude=Decimal("76.19"), established=2012)
        cls.dkg = Station.objects.create(name="Dakshin Gangotri", code="DKG", latitude=Decimal("-70.08"),
                                         longitude=Decimal("12.00"), status=Station.Status.INACTIVE,
                                         established=1983)

        cls.hq = make_user("hq", "Administrator", email="hq@example.org")
        cls.mai_leader = make_user("mai_leader", "Station Leader", cls.mai, email="leader@maitri.example.org")
        cls.bha_leader = make_user("bha_leader", "Station Leader", cls.bha, email="leader@bharati.example.org")
        cls.mai_operator = make_user("mai_operator", "Operator", cls.mai, email="ops@maitri.example.org")
        cls.bha_operator = make_user("bha_operator", "Operator", cls.bha)

        cls.expedition = Expedition.objects.create(code="ISEA-45", name="45th expedition", start_date=date(2025, 11, 1))
        cls.mai_member = Member.objects.create(full_name="Ravi Kumar", station=cls.mai, designation="Station doctor",
                                               expedition=cls.expedition)
        cls.bha_member = Member.objects.create(full_name="Priya Shah", station=cls.bha, designation="Engineer",
                                               expedition=cls.expedition)
        cls.mai_diesel = Item.objects.create(station=cls.mai, name="Arctic diesel", category="FUEL", unit="litres",
                                             quantity=Decimal("500"), min_threshold=Decimal("100"))
        cls.bha_rice = Item.objects.create(station=cls.bha, name="Rice", category="FOOD", unit="kg",
                                           quantity=Decimal("5"), min_threshold=Decimal("50"))   # low stock
        cls.mai_generator = Equipment.objects.create(station=cls.mai, name="DG set 1", kind="GENERATOR")
        cls.bha_generator = Equipment.objects.create(station=cls.bha, name="DG set A", kind="GENERATOR")
        cls.bha_incident = Incident.objects.create(station=cls.bha, title="Generator trip", description="Tripped",
                                                   severity="LOW")
        cls.mai_log = FieldLog.objects.create(station=cls.mai, activity="Ice core drilling", location="Site 3")
        cls.bha_log = FieldLog.objects.create(station=cls.bha, activity="Aurora camera check")

    def login(self, user):
        self.client.force_login(user)
        return user
