from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse


class Item(models.Model):
    class Category(models.TextChoices):
        FUEL = "FUEL", "Fuel & lubricants"
        FOOD = "FOOD", "Food & rations"
        MEDICAL = "MEDICAL", "Medical supplies"
        SPARES = "SPARES", "Spare parts"
        SCIENTIFIC = "SCIENTIFIC", "Scientific consumables"
        SAFETY = "SAFETY", "Safety & survival gear"
        GENERAL = "GENERAL", "General stores"

    station = models.ForeignKey("stations.Station", on_delete=models.CASCADE, related_name="items")
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=12, choices=Category.choices, default=Category.GENERAL)
    unit = models.CharField(max_length=20, default="units", help_text="litres, kg, units, cylinders ...")
    quantity = models.DecimalField(
        "in stock", max_digits=12, decimal_places=2, default=Decimal("0"), validators=[MinValueValidator(0)],
    )
    min_threshold = models.DecimalField(
        "minimum stock level", max_digits=12, decimal_places=2, default=Decimal("0"),
        help_text="An alert is shown when stock falls to or below this level.",
    )
    storage_location = models.CharField(max_length=100, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["station__name", "category", "name"]
        unique_together = [("station", "name")]
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gte=0), name="item_quantity_not_negative"),
        ]
        verbose_name = "stock item"

    def __str__(self):
        return f"{self.name} ({self.station.code})"

    def get_absolute_url(self):
        return reverse("inventory:item_detail", args=[self.pk])

    @property
    def is_low(self):
        return self.quantity <= self.min_threshold

    @property
    def stock_status(self):
        return "LOW" if self.is_low else "OK"

