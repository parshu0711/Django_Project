from decimal import Decimal

from django.urls import reverse

from core.testing import PolarTestCase


def item_form(item, **changes):
    data = {"name": item.name, "category": item.category, "unit": item.unit, "quantity": str(item.quantity),
            "min_threshold": str(item.min_threshold), "storage_location": item.storage_location}
    data.update(changes)
    return data


class StockTests(PolarTestCase):
    def test_operator_updates_the_stock_count(self):
        self.login(self.mai_operator)
        response = self.client.post(reverse("inventory:item_edit", args=[self.mai_diesel.pk]),
                                    item_form(self.mai_diesel, quantity="380.5"))
        self.assertRedirects(response, reverse("inventory:item_detail", args=[self.mai_diesel.pk]))
        self.mai_diesel.refresh_from_db()
        self.assertEqual(self.mai_diesel.quantity, Decimal("380.5"))

    def test_negative_stock_is_refused(self):
        self.login(self.mai_leader)
        response = self.client.post(reverse("inventory:item_edit", args=[self.mai_diesel.pk]),
                                    item_form(self.mai_diesel, quantity="-5"))
        self.assertIn("quantity", response.context["form"].errors)

    def test_operator_cannot_add_items(self):
        self.login(self.mai_operator)
        response = self.client.get(reverse("inventory:item_create"))
        self.assertContains(response, "Operators can&#x27;t add stock items", status_code=403)

    def test_station_cannot_be_changed_on_edit(self):
        self.login(self.hq)
        form = self.client.get(reverse("inventory:item_edit", args=[self.mai_diesel.pk])).context["form"]
        self.assertNotIn("station", form.fields)

    def test_low_stock_filter(self):
        self.login(self.hq)
        response = self.client.get(reverse("inventory:item_list"), {"low": 1})
        self.assertEqual(list(response.context["page"]), [self.bha_rice])
        self.assertEqual(response.context["title"], "Low-stock items")

    def test_csv_export(self):
        self.login(self.mai_leader)
        response = self.client.get(reverse("inventory:item_list"), {"export": "csv"})
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("Arctic diesel", response.content.decode())
        self.assertNotIn("Rice", response.content.decode())          # Bharati's stock is not exported
