"""Three roles (Operator < Station Leader < Administrator) and the one rule table they follow."""
import importlib

from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts import permissions
from accounts.permissions import ADMIN, LEADER, OPERATOR, RULES
from core.mixins import StationScopedMixin
from core.testing import PolarFixtures
from operations.models import Incident, MaintenanceTask
from research.models import FieldLog


def subclasses(cls):
    for sub in cls.__subclasses__():
        yield sub
        yield from subclasses(sub)


class RuleTableTests(PolarFixtures, TestCase):
    def test_every_area_with_pages_is_in_the_rule_table(self):
        bases = {view.url_base for view in subclasses(StationScopedMixin) if getattr(view, "url_base", None)}
        self.assertEqual(bases - set(RULES), set())

    def test_ranks_follow_the_ladder(self):
        self.assertEqual([u.rank for u in (self.mai_operator, self.mai_leader, self.hq, self.mai_sensor)], [1, 2, 3, 0])
        self.assertFalse(self.mai_operator.can_manage)
        self.assertTrue(self.mai_leader.can_manage)

    def test_only_three_roles_are_offered_to_people(self):
        User = get_user_model()
        self.assertEqual(User.HUMAN_ROLES, (User.Role.HQ_ADMIN, User.Role.STATION_LEADER, User.Role.OPERATOR))
        self.assertEqual(User.SIGNUP_ROLES, (User.Role.STATION_LEADER, User.Role.OPERATOR))

    def test_sensors_and_anonymous_users_can_never_write(self):
        from django.contrib.auth.models import AnonymousUser
        for user in (self.mai_sensor, AnonymousUser()):
            self.assertFalse(permissions.can_create(user, "operations:incident"))

    def test_unknown_area_is_closed_to_station_staff(self):
        self.assertFalse(permissions.can_create(self.mai_leader, "nowhere:thing"))
        self.assertTrue(permissions.can_create(self.hq, "nowhere:thing"))


class PagePermissionTests(PolarFixtures, TestCase):
    """Every create page, and every edit page we have a record for, follows RULES for each role."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.mai_incident = Incident.objects.create(station=cls.mai, title="Fuel leak", description="Drip",
                                                   severity=Incident.Severity.LOW)
        cls.task = MaintenanceTask.objects.create(equipment=cls.mai_generator, title="Oil change")
        cls.log = FieldLog.objects.create(project=cls.mai_project, activity="Snow pit")

    def edit_targets(self):
        return {
            "stations:station": self.mai, "personnel:expedition": self.expedition, "personnel:member": self.mai_member,
            "inventory:item": self.mai_diesel, "operations:equipment": self.mai_generator,
            "research:project": self.mai_project, "operations:incident": self.mai_incident,
            "operations:task": self.task, "research:log": self.log,
        }

    def expect(self, rank, needed):
        return 200 if rank >= needed else 403

    def test_create_pages(self):
        for user, rank in ((self.mai_operator, OPERATOR), (self.mai_leader, LEADER), (self.hq, ADMIN)):
            self.login(user)
            for key, (_, add, _) in RULES.items():
                with self.subTest(user=user.username, page=f"{key}_create"):
                    status = self.client.get(reverse(f"{key}_create")).status_code
                    self.assertEqual(status, self.expect(rank, add))

    def test_edit_pages(self):
        for user, rank in ((self.mai_operator, OPERATOR), (self.mai_leader, LEADER), (self.hq, ADMIN)):
            self.login(user)
            for key, obj in self.edit_targets().items():
                with self.subTest(user=user.username, page=f"{key}_edit"):
                    status = self.client.get(reverse(f"{key}_edit", args=[obj.pk])).status_code
                    self.assertEqual(status, self.expect(rank, RULES[key][2]))

    def test_denied_page_says_who_to_ask(self):
        self.login(self.mai_operator)
        response = self.client.get(reverse("operations:equipment_create"))
        self.assertContains(response, "Operators can&#x27;t add equipment. Ask your station leader.", status_code=403)

    def test_blocked_posts_change_nothing(self):
        self.login(self.mai_operator)
        response = self.client.post(reverse("inventory:item_create"), {
            "station": self.mai.pk, "name": "Contraband", "category": "FOOD", "unit": "kg",
            "quantity": "1", "min_threshold": "0",
        })
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.mai_diesel.__class__.objects.filter(name="Contraband").exists())

    def test_operator_can_make_day_to_day_entries(self):
        self.login(self.mai_operator)
        self.client.post(reverse("operations:incident_create"), {
            "station": self.mai.pk, "title": "Whiteout", "category": "WEATHER", "severity": "MEDIUM",
            "status": "OPEN", "reported_at": "2026-11-21T10:00", "description": "Visibility under 50 m",
        })
        self.assertTrue(Incident.objects.filter(title="Whiteout", reported_by=self.mai_operator).exists())


class ButtonVisibilityTests(PolarFixtures, TestCase):
    def test_operator_sees_no_buttons_for_leader_only_areas(self):
        self.login(self.mai_operator)
        items = self.client.get(reverse("inventory:item_list"))
        self.assertIsNone(items.context["create_name"])
        self.assertIsNone(items.context["edit_name"])
        tasks = self.client.get(reverse("operations:task_list"))
        self.assertEqual(tasks.context["create_name"], "operations:task_create")
        equipment = self.client.get(self.mai_generator.get_absolute_url())
        self.assertIsNone(equipment.context["edit_name"])
        self.assertTrue(equipment.context["related_blocks"][0]["add_url"])   # can still add a maintenance task

    def test_dashboard_actions_follow_the_role(self):
        self.login(self.mai_operator)
        page = self.client.get(reverse("core:dashboard"))
        self.assertContains(page, reverse("operations:incident_create"))
        self.assertNotContains(page, reverse("stations:sitrep_create"))
        self.login(self.mai_leader)
        self.assertContains(self.client.get(reverse("core:dashboard")), reverse("stations:sitrep_create"))

    def test_station_page_edit_button_is_admin_only(self):
        edit = reverse("stations:station_edit", args=[self.mai.pk])
        self.login(self.mai_leader)
        self.assertNotContains(self.client.get(self.mai.get_absolute_url()), edit)
        self.login(self.hq)
        self.assertContains(self.client.get(self.mai.get_absolute_url()), edit)


class ApiRoleTests(PolarFixtures, TestCase):
    def post(self, url, payload):
        return self.client.post(url, payload, content_type="application/json")

    def test_operator_can_log_readings_and_report_incidents(self):
        self.login(self.mai_operator)
        weather = {"station": "MAI", "temperature_c": -12.0, "wind_speed_kmh": 20, "pressure_hpa": 985}
        self.assertEqual(self.post("/api/weather/", weather).status_code, 201)
        incident = {"station": "MAI", "title": "Whiteout", "description": "x"}
        self.assertEqual(self.post("/api/incidents/", incident).status_code, 201)

    def test_only_leaders_update_incidents(self):
        incident = Incident.objects.create(station=self.mai, title="Leak", description="x")
        url = f"/api/incidents/{incident.pk}/"
        self.login(self.mai_operator)
        response = self.client.patch(url, {"status": "RESOLVED"}, content_type="application/json")
        self.assertEqual(response.status_code, 403)
        self.assertIn("Ask your station leader", response.json()["detail"])
        self.login(self.mai_leader)
        response = self.client.patch(url, {"status": "RESOLVED"}, content_type="application/json")
        self.assertEqual(response.status_code, 200)

    def test_sensor_uploads_still_work(self):
        auth = {"HTTP_AUTHORIZATION": f"Token {self.mai_token.key}"}
        response = self.client.post("/api/power/", {"station": "MAI", "fuel_level_pct": 70},
                                    content_type="application/json", **auth)
        self.assertEqual(response.status_code, 201)


class RolesPageTests(PolarFixtures, TestCase):
    def test_page_shows_the_table_and_marks_my_role(self):
        self.login(self.mai_operator)
        response = self.client.get(reverse("accounts:roles"))
        self.assertContains(response, "Roles &amp; access")
        self.assertEqual(len(response.context["rows"]), len(RULES))
        self.assertEqual([r["mine"] for r in response.context["roles"]], [False, False, True])
        self.assertNotContains(response, "Sensor / gateway")

    def test_page_needs_sign_in(self):
        self.assertEqual(self.client.get(reverse("accounts:roles")).status_code, 302)


class RoleMigrationTests(PolarFixtures, TestCase):
    def test_old_station_roles_become_operators(self):
        User = get_user_model()
        migration = importlib.import_module("accounts.migrations.0005_three_roles")
        old = {}
        for role in migration.OLD_STATION_ROLES:
            user = User.objects.create_user(f"old_{role.lower()}")
            User.objects.filter(pk=user.pk).update(role=role)
            old[role] = user.pk
        migration.to_operator(django_apps, None)
        self.assertEqual(set(User.objects.filter(pk__in=old.values()).values_list("role", flat=True)), {"OPERATOR"})
        self.assertEqual(User.objects.get(pk=self.mai_leader.pk).role, "STATION_LEADER")
