from django.urls import reverse

from core.testing import PolarTestCase

from .models import SitRep


class StationPageTests(PolarTestCase):
    def test_station_staff_only_see_their_station(self):
        self.login(self.mai_leader)
        response = self.client.get(reverse("stations:station_list"))
        self.assertEqual([s.code for s in response.context["page"]], ["MAI"])
        self.assertEqual(self.client.get(reverse("stations:station_detail", args=[self.bha.pk])).status_code, 404)

    def test_station_page_renders(self):
        self.login(self.mai_operator)
        response = self.client.get(reverse("stations:station_detail", args=[self.mai.pk]))
        self.assertContains(response, "Maitri")
        self.assertContains(response, "70°46′S")                    # coordinates as degrees and minutes

    def test_only_hq_edits_stations(self):
        self.login(self.mai_leader)
        self.assertEqual(self.client.get(reverse("stations:station_edit", args=[self.mai.pk])).status_code, 403)
        self.login(self.hq)
        self.assertEqual(self.client.get(reverse("stations:station_edit", args=[self.mai.pk])).status_code, 200)

    def test_station_code_is_saved_in_capitals(self):
        self.login(self.hq)
        self.client.post(reverse("stations:station_create"), {
            "name": "Himadri", "code": "him", "status": "SEASONAL", "latitude": "78.9", "longitude": "11.9",
            "capacity_winter": 0, "capacity_summer": 8,
        })
        self.assertTrue(self.mai.__class__.objects.filter(code="HIM").exists())


class SitRepTests(PolarTestCase):
    def sitrep(self, **changes):
        data = {"station": self.mai.pk, "report_date": "2026-11-20", "overall_status": "GREEN",
                "personnel_on_station": 24, "activities": "Routine operations"}
        data.update(changes)
        return data

    def test_leader_files_a_sitrep_and_is_the_author(self):
        self.login(self.mai_leader)
        response = self.client.post(reverse("stations:sitrep_create"), self.sitrep())
        sitrep = SitRep.objects.get()
        self.assertRedirects(response, reverse("stations:sitrep_detail", args=[sitrep.pk]))
        self.assertEqual(sitrep.author, self.mai_leader)

    def test_operator_cannot_file_a_sitrep(self):
        self.login(self.mai_operator)
        self.assertEqual(self.client.post(reverse("stations:sitrep_create"), self.sitrep()).status_code, 403)
        self.assertFalse(SitRep.objects.exists())

    def test_leader_cannot_file_for_another_station(self):
        self.login(self.mai_leader)
        response = self.client.post(reverse("stations:sitrep_create"), self.sitrep(station=self.bha.pk))
        self.assertIn("station", response.context["form"].errors)
