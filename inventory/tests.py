"""Stock items: counting stock, the low-stock list and the no-negative-stock rule."""
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from core.testing import PolarFixtures

from .models import Item


def item_form(item, **changes):
    return {"name": item.name, "category": item.category, "unit": item.unit, "quantity": str(item.quantity),
            "min_threshold": str(item.min_threshold), "storage_location": item.storage_location, **changes}


class StockCountTests(PolarFixtures, TestCase):
    def test_operator_updates_the_stock_count(self):
        self.login(self.mai_operator)
        response = self.client.post(reverse("inventory:item_edit", args=[self.mai_diesel.pk]),
                                    item_form(self.mai_diesel, quantity="380.5"))
        self.assertRedirects(response, self.mai_diesel.get_absolute_url())
        self.mai_diesel.refresh_from_db()
        self.assertEqual(self.mai_diesel.quantity, Decimal("380.5"))

    def test_negative_stock_is_refused_by_the_form(self):
        self.login(self.mai_leader)
        response = self.client.post(reverse("inventory:item_edit", args=[self.mai_diesel.pk]),
                                    item_form(self.mai_diesel, quantity="-5"))
        self.assertEqual(response.status_code, 200)                   # form shown again with the error
        self.assertIn("quantity", response.context["form"].errors)
        self.mai_diesel.refresh_from_db()
        self.assertEqual(self.mai_diesel.quantity, Decimal("500"))

    def test_database_refuses_negative_stock(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Item.objects.filter(pk=self.mai_diesel.pk).update(quantity=Decimal("-1"))

    def test_item_station_cannot_be_changed_after_creation(self):
        self.login(self.hq)
        form = self.client.get(reverse("inventory:item_edit", args=[self.mai_diesel.pk])).context["form"]
        self.assertNotIn("station", form.fields)

    def test_operator_cannot_add_new_items(self):
        self.login(self.mai_operator)
        self.assertEqual(self.client.get(reverse("inventory:item_create")).status_code, 403)


class LowStockTests(PolarFixtures, TestCase):
    def test_low_stock_flag(self):
        self.assertTrue(self.bha_rice.is_low)
        self.assertEqual(self.bha_rice.stock_status, "LOW")
        self.assertFalse(self.mai_diesel.is_low)

    def test_low_filter_lists_only_low_items(self):
        self.login(self.hq)
        response = self.client.get(reverse("inventory:item_list"), {"low": 1})
        self.assertEqual(list(response.context["object_list"]), [self.bha_rice])
        self.assertEqual(response.context["title"], "Low-stock items")
