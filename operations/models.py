from datetime import timedelta

from django.contrib.auth.models import User
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Equipment(models.Model):
    class Kind(models.TextChoices):
        GENERATOR = "GENERATOR", "Power generator"
        RENEWABLE = "RENEWABLE", "Solar / wind system"
        VEHICLE = "VEHICLE", "Vehicle / snow-cat"
        COMMS = "COMMS", "Communication"
        HVAC = "HVAC", "Heating & ventilation"
        WATER = "WATER", "Water / desalination"
        SCIENTIFIC = "SCIENTIFIC", "Scientific instrument"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        OPERATIONAL = "OPERATIONAL", "Operational"
        STANDBY = "STANDBY", "Standby"
        MAINTENANCE = "MAINTENANCE", "Under maintenance"
        FAULTY = "FAULTY", "Faulty"

    station = models.ForeignKey("stations.Station", on_delete=models.CASCADE, related_name="equipment")
    name = models.CharField(max_length=120)
    kind = models.CharField("type", max_length=12, choices=Kind.choices, default=Kind.OTHER)
    serial_number = models.CharField(max_length=60, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPERATIONAL)
    commissioned_on = models.DateField(null=True, blank=True)
    last_serviced_on = models.DateField(null=True, blank=True)
    service_interval_days = models.PositiveSmallIntegerField(default=90)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["station__name", "kind", "name"]
        verbose_name_plural = "equipment"

    def __str__(self):
        return f"{self.name} ({self.station.code})"

    def get_absolute_url(self):
        return reverse("operations:equipment_detail", args=[self.pk])

    @property
    def next_service_due(self):
        if self.last_serviced_on and self.service_interval_days:
            return self.last_serviced_on + timedelta(days=self.service_interval_days)
        return None

    @property
    def service_state(self):
        due = self.next_service_due
        if not due:
            return "UNKNOWN"
        today = timezone.localdate()
        if due < today:
            return "OVERDUE"
        if due <= today + timedelta(days=14):
            return "DUE_SOON"
        return "OK"

    @property
    def status_colour(self):
        return {"OPERATIONAL": "success", "STANDBY": "info", "MAINTENANCE": "warning", "FAULTY": "danger"}[self.status]

    @property
    def service_colour(self):
        return {"OK": "success", "DUE_SOON": "warning", "OVERDUE": "danger"}.get(self.service_state, "secondary")


class Incident(models.Model):
    class Severity(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        CRITICAL = "CRITICAL", "Critical"

    class Category(models.TextChoices):
        MEDICAL = "MEDICAL", "Medical"
        EQUIPMENT = "EQUIPMENT", "Equipment / power"
        WEATHER = "WEATHER", "Weather"
        SAFETY = "SAFETY", "Safety / fire"
        COMMS = "COMMS", "Communication loss"
        ENVIRONMENT = "ENVIRONMENT", "Environmental (spill / waste)"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged by HQ"
        RESOLVED = "RESOLVED", "Resolved"

    station = models.ForeignKey("stations.Station", on_delete=models.CASCADE, related_name="incidents")
    title = models.CharField(max_length=150)
    category = models.CharField(max_length=12, choices=Category.choices, default=Category.OTHER)
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.MEDIUM)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    description = models.TextField()
    action_taken = models.TextField(blank=True)
    reported_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="incidents_reported"
    )
    reported_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(null=True, blank=True)
    auto_generated = models.BooleanField(default=False, help_text="Raised automatically from sensor data")

    class Meta:
        ordering = ["-reported_at"]
        verbose_name = "incident / alert"
        verbose_name_plural = "incidents & alerts"

    def __str__(self):
        return f"{self.station.code}: {self.title}"

    def get_absolute_url(self):
        return reverse("operations:incident_detail", args=[self.pk])

    @property
    def severity_colour(self):
        return {"LOW": "secondary", "MEDIUM": "info", "HIGH": "warning", "CRITICAL": "danger"}[self.severity]

    @property
    def status_colour(self):
        return {"OPEN": "danger", "ACKNOWLEDGED": "warning", "RESOLVED": "success"}[self.status]

    @property
    def is_serious(self):
        return self.severity in ("HIGH", "CRITICAL")

    def save(self, *args, **kwargs):
        if self.status == self.Status.RESOLVED and not self.resolved_at:
            self.resolved_at = timezone.now()
        elif self.status != self.Status.RESOLVED:
            self.resolved_at = None
        super().save(*args, **kwargs)
