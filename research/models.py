from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class FieldLog(models.Model):
    station = models.ForeignKey("stations.Station", on_delete=models.CASCADE, related_name="field_logs")
    log_date = models.DateField(default=timezone.localdate)
    location = models.CharField(max_length=150, blank=True)
    activity = models.TextField()
    data_collected = models.TextField("samples / data collected", blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="field_logs"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-log_date", "-created_at"]
        verbose_name = "field log"

    def __str__(self):
        return f"{self.station.code} log {self.log_date:%d %b %Y}"

    def get_absolute_url(self):
        return reverse("research:log_detail", args=[self.pk])
