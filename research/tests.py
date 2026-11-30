from django.urls import reverse

from core.testing import PolarTestCase

from .models import FieldLog


class FieldLogTests(PolarTestCase):
    def test_operator_writes_a_log_and_is_the_author(self):
        self.login(self.mai_operator)
        self.client.post(reverse("research:log_create"), {
            "station": self.mai.pk, "log_date": "2026-11-20", "activity": "Snow pit sampling",
        })
        self.assertEqual(FieldLog.objects.get(activity="Snow pit sampling").author, self.mai_operator)

    def test_logs_are_scoped_to_the_station(self):
        self.login(self.bha_operator)
        logs = self.client.get(reverse("research:log_list")).context["page"]
        self.assertEqual([log.activity for log in logs], ["Aurora camera check"])
        self.assertEqual(self.client.get(reverse("research:log_detail", args=[self.mai_log.pk])).status_code, 404)

    def test_search(self):
        self.login(self.hq)
        logs = self.client.get(reverse("research:log_list"), {"q": "core"}).context["page"]
        self.assertEqual([log.activity for log in logs], ["Ice core drilling"])
