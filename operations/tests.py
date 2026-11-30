from datetime import timedelta
from unittest import mock

from django.core import mail
from django.urls import reverse
from django.utils import timezone

from core.testing import PolarTestCase

from .models import Equipment, Incident


def incident_form(station, **changes):
    data = {"station": station.pk, "title": "Fuel leak", "category": "EQUIPMENT", "severity": "MEDIUM",
            "status": "OPEN", "reported_at": "2026-11-21T10:00", "description": "Drip under tank 2"}
    data.update(changes)
    return data


class IncidentTests(PolarTestCase):
    def test_operator_reports_an_incident(self):
        self.login(self.mai_operator)
        self.client.post(reverse("operations:incident_create"), incident_form(self.mai))
        incident = Incident.objects.get(title="Fuel leak")
        self.assertEqual(incident.reported_by, self.mai_operator)

    def test_serious_incident_emails_hq_and_the_station_leader(self):
        self.login(self.mai_operator)
        self.client.post(reverse("operations:incident_create"), incident_form(self.mai, severity="HIGH"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(sorted(mail.outbox[0].to), ["hq@example.org", "leader@maitri.example.org"])
        self.assertIn("[PolarOps][HIGH]", mail.outbox[0].subject)

    def test_minor_incident_sends_no_email(self):
        self.login(self.mai_operator)
        self.client.post(reverse("operations:incident_create"), incident_form(self.mai, severity="LOW"))
        self.assertEqual(len(mail.outbox), 0)

    def test_escalation_sends_an_email(self):
        incident = Incident.objects.create(station=self.mai, title="Leak", description="x", severity="MEDIUM")
        self.login(self.mai_leader)
        self.client.post(reverse("operations:incident_edit", args=[incident.pk]),
                         incident_form(self.mai, title="Leak", severity="CRITICAL"))
        self.assertIn("[ESCALATED]", mail.outbox[0].subject)
        self.assertIn("escalated from Medium", mail.outbox[0].body)

    def test_mail_outage_does_not_lose_the_incident(self):
        self.login(self.mai_operator)
        with mock.patch("operations.notify.send_mail", side_effect=OSError("satellite link down")):
            self.client.post(reverse("operations:incident_create"), incident_form(self.mai, severity="CRITICAL"))
        self.assertTrue(Incident.objects.filter(title="Fuel leak").exists())

    def test_only_hq_acknowledges(self):
        incident = Incident.objects.create(station=self.mai, title="Leak", description="x")
        self.login(self.mai_leader)
        response = self.client.post(reverse("operations:incident_edit", args=[incident.pk]),
                                    incident_form(self.mai, title="Leak", status="ACKNOWLEDGED"))
        self.assertIn("status", response.context["form"].errors)
        self.login(self.hq)
        self.client.post(reverse("operations:incident_edit", args=[incident.pk]),
                         incident_form(self.mai, title="Leak", status="ACKNOWLEDGED"))
        incident.refresh_from_db()
        self.assertEqual(incident.status, "ACKNOWLEDGED")

    def test_operator_cannot_edit_incidents(self):
        self.login(self.bha_operator)
        response = self.client.get(reverse("operations:incident_edit", args=[self.bha_incident.pk]))
        self.assertEqual(response.status_code, 403)

    def test_resolving_stamps_the_time(self):
        incident = self.bha_incident
        incident.status = Incident.Status.RESOLVED
        incident.save()
        self.assertIsNotNone(incident.resolved_at)
        incident.status = Incident.Status.OPEN
        incident.save()
        self.assertIsNone(incident.resolved_at)

    def test_open_filter_and_station_scoping(self):
        self.login(self.mai_leader)
        response = self.client.get(reverse("operations:incident_list"), {"open": 1})
        self.assertEqual(list(response.context["page"]), [])     # the open incident is at Bharati


class EquipmentTests(PolarTestCase):
    def test_service_state(self):
        today = timezone.localdate()
        eq = Equipment(station=self.mai, name="x", service_interval_days=90)
        self.assertEqual(eq.service_state, "UNKNOWN")
        eq.last_serviced_on = today - timedelta(days=10)
        self.assertEqual(eq.service_state, "OK")
        eq.last_serviced_on = today - timedelta(days=80)
        self.assertEqual(eq.service_state, "DUE_SOON")
        eq.last_serviced_on = today - timedelta(days=100)
        self.assertEqual(eq.service_state, "OVERDUE")

    def test_operator_updates_equipment_but_cannot_add_it(self):
        self.login(self.mai_operator)
        self.assertEqual(self.client.get(reverse("operations:equipment_create")).status_code, 403)
        self.client.post(reverse("operations:equipment_edit", args=[self.mai_generator.pk]), {
            "station": self.mai.pk, "name": "DG set 1", "kind": "GENERATOR", "status": "MAINTENANCE",
            "last_serviced_on": "2026-11-20", "service_interval_days": 60,
        })
        self.mai_generator.refresh_from_db()
        self.assertEqual(self.mai_generator.status, "MAINTENANCE")
