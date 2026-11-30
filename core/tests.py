import json
from datetime import timedelta

from django.core import mail
from django.urls import reverse
from django.utils import timezone

from core.page import csv_response
from core.testing import PolarTestCase
from operations.models import Incident
from telemetry.models import PowerReading, WeatherReading

LIST_PAGES = [
    "stations:station_list", "stations:sitrep_list", "personnel:member_list", "personnel:expedition_list",
    "inventory:item_list", "operations:equipment_list", "operations:incident_list", "telemetry:weather_list",
    "telemetry:power_list", "research:log_list",
]


class PageTests(PolarTestCase):
    def test_every_list_page_renders_for_every_role(self):
        for user in (self.hq, self.mai_leader, self.mai_operator):
            self.login(user)
            for name in LIST_PAGES:
                with self.subTest(user=user.username, page=name):
                    self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_every_list_exports_csv(self):
        self.login(self.hq)
        for name in LIST_PAGES:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name), {"export": "csv"})["Content-Type"], "text/csv")

    def test_landing_page_shows_only_public_facts(self):
        response = self.client.get(reverse("core:landing"))
        self.assertContains(response, "Maitri")
        self.assertNotContains(response, "Generator trip")          # no incidents for the public
        self.assertNotContains(response, self.mai.api_key)

    def test_no_access_page_says_why(self):
        self.login(self.mai_operator)
        response = self.client.get(reverse("operations:equipment_create"))
        self.assertContains(response, "Operators can&#x27;t add equipment", status_code=403)


class DashboardTests(PolarTestCase):
    def test_hq_sees_every_station(self):
        self.login(self.hq)
        response = self.client.get(reverse("core:dashboard"))
        self.assertEqual({c["station"].code for c in response.context["cards"]}, {"MAI", "BHA", "DKG"})
        self.assertEqual(response.context["kpis"]["low_stock"], 1)

    def test_station_user_sees_only_their_station(self):
        self.login(self.mai_operator)
        response = self.client.get(reverse("core:dashboard"))
        self.assertEqual([c["station"].code for c in response.context["cards"]], ["MAI"])
        self.assertNotContains(response, "Generator trip")          # Bharati's incident
        self.assertNotContains(response, reverse("stations:sitrep_create"))   # operators don't file SITREPs

    def test_charts_survive_a_paused_feed(self):
        stopped = timezone.now() - timedelta(days=4)
        for hour in range(80):
            at = stopped - timedelta(hours=hour)
            WeatherReading.objects.create(station=self.mai, recorded_at=at, temperature_c=-8, wind_speed_kmh=20,
                                          pressure_hpa=985)
        self.login(self.mai_leader)
        response = self.client.get(reverse("core:dashboard"))
        self.assertEqual(len(response.context["chart_data"]["temperature"][0]["points"]), 73)
        self.assertContains(response, "Feed paused · last reading 4 days ago")

    def test_menu_highlights_the_current_section(self):
        self.login(self.hq)
        html = self.client.get(reverse("inventory:item_list")).content.decode()
        self.assertIn('class="nav-link active" href="/inventory/items/"', html)


class CsvTests(PolarTestCase):
    def test_formulas_are_neutralised_but_negative_numbers_kept(self):
        text = csv_response("x", ["a", "b"], [["=cmd()", -12.5]]).content.decode()
        self.assertIn("'=cmd()", text)
        self.assertIn("-12.5", text)


class SensorUploadTests(PolarTestCase):
    def post(self, url, body, key=None):
        headers = {"HTTP_X_API_KEY": key if key is not None else self.mai.api_key}
        return self.client.post(url, json.dumps(body), content_type="application/json", **headers)

    def test_upload_with_the_station_key(self):
        response = self.post("/api/weather/", {"temperature_c": -12, "wind_speed_kmh": 20, "pressure_hpa": 985})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["station"], "MAI")

    def test_wrong_or_missing_key(self):
        self.assertEqual(self.post("/api/weather/", {}, key="wrong").status_code, 401)
        self.assertEqual(self.post("/api/weather/", {}, key="").status_code, 401)

    def test_key_only_works_for_its_own_station(self):
        response = self.post("/api/weather/", {"station": "BHA", "temperature_c": -5, "wind_speed_kmh": 5,
                                               "pressure_hpa": 990})
        self.assertEqual(response.status_code, 400)

    def test_resent_batch_skips_stored_readings(self):
        stamp = "2026-11-19T06:00:00Z"
        batch = [{"recorded_at": stamp, "fuel_level_pct": 60}, {"recorded_at": "2026-11-19T06:30:00Z",
                                                                "fuel_level_pct": 59}]
        self.post("/api/power/", batch[:1])
        response = self.post("/api/power/", batch)
        self.assertEqual((response.json()["created"], response.json()["skipped"]), (1, 1))
        self.assertEqual(PowerReading.objects.count(), 2)

    def test_upload_runs_the_alert_rules(self):
        self.post("/api/weather/", {"temperature_c": -12, "wind_speed_kmh": 140, "pressure_hpa": 970})
        self.assertTrue(Incident.objects.filter(auto_generated=True, station=self.mai).exists())
        self.assertEqual(len(mail.outbox), 1)


class WebsiteApiTests(PolarTestCase):
    def test_lists_need_sign_in_and_are_scoped(self):
        self.assertEqual(self.client.get("/api/live/").status_code, 401)
        self.login(self.bha_operator)
        stations = self.client.get("/api/live/").json()["stations"]
        self.assertEqual([s["code"] for s in stations], ["BHA"])

    def test_bad_since_is_a_400(self):
        self.login(self.hq)
        self.assertEqual(self.client.get("/api/weather/", {"since": "yesterday"}).status_code, 400)

    def test_operator_reports_but_only_leaders_update(self):
        self.login(self.mai_operator)
        response = self.client.post("/api/incidents/", json.dumps({"station": "MAI", "title": "Whiteout",
                                                                   "description": "x"}), content_type="application/json")
        self.assertEqual(response.status_code, 201)
        pk = response.json()["id"]
        patch = json.dumps({"status": "RESOLVED"})
        self.assertEqual(self.client.patch(f"/api/incidents/{pk}/", patch, content_type="application/json").status_code, 403)
        self.login(self.mai_leader)
        response = self.client.patch(f"/api/incidents/{pk}/", patch, content_type="application/json")
        self.assertEqual(response.json()["status"], "RESOLVED")
