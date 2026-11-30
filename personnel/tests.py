from django.urls import reverse

from core.testing import PolarTestCase

from .models import MedicalCheck


class MemberTests(PolarTestCase):
    def test_members_are_scoped_to_the_station(self):
        self.login(self.bha_operator)
        response = self.client.get(reverse("personnel:member_list"))
        self.assertEqual([m.full_name for m in response.context["page"]], ["Priya Shah"])
        self.assertEqual(self.client.get(reverse("personnel:member_detail", args=[self.mai_member.pk])).status_code, 404)

    def test_operator_cannot_add_members(self):
        self.login(self.mai_operator)
        self.assertEqual(self.client.get(reverse("personnel:member_create")).status_code, 403)

    def test_linked_user_list_only_has_own_station_users(self):
        self.login(self.mai_leader)
        form = self.client.get(reverse("personnel:member_create")).context["form"]
        self.assertEqual(set(form.fields["user"].queryset), {self.mai_leader, self.mai_operator})


class MedicalPrivacyTests(PolarTestCase):
    def test_operators_cannot_see_medical_checks(self):
        self.login(self.mai_operator)
        self.assertEqual(self.client.get(reverse("personnel:medical_list")).status_code, 403)
        page = self.client.get(reverse("personnel:member_detail", args=[self.mai_member.pk]))
        self.assertIsNone(page.context["medical_checks"])
        self.assertNotContains(page, "Medical checks")

    def test_leader_records_a_check_and_is_the_examiner(self):
        self.login(self.mai_leader)
        self.client.post(reverse("personnel:medical_create"), {
            "member": self.mai_member.pk, "checked_on": "2026-11-20", "bp_systolic": 120, "bp_diastolic": 80,
            "fit_for_duty": "on",
        })
        check = MedicalCheck.objects.get()
        self.assertEqual(check.examiner, self.mai_leader)
        self.assertEqual(check.blood_pressure, "120/80")

    def test_leader_cannot_pick_another_stations_crew(self):
        self.login(self.mai_leader)
        response = self.client.post(reverse("personnel:medical_create"), {
            "member": self.bha_member.pk, "checked_on": "2026-11-20",
        })
        self.assertIn("member", response.context["form"].errors)


class ExpeditionTests(PolarTestCase):
    def test_only_hq_adds_expeditions(self):
        self.login(self.mai_leader)
        self.assertEqual(self.client.get(reverse("personnel:expedition_create")).status_code, 403)
        self.login(self.hq)
        self.client.post(reverse("personnel:expedition_create"),
                         {"code": "ISEA-46", "name": "46th expedition", "start_date": "2026-11-01"})
        self.assertTrue(self.expedition.__class__.objects.filter(code="ISEA-46").exists())
