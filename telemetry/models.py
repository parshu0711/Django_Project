from django.db import models
from django.utils import timezone


def time_ago(moment):
    """'5 min ago', '3 h ago' or '2 days ago', shown next to the latest readings."""
    if not moment:
        return "never"
    minutes = int((timezone.now() - moment).total_seconds() // 60)
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{minutes} min ago"
    if minutes < 48 * 60:
        return f"{minutes // 60} h ago"
    return f"{minutes // (24 * 60)} days ago"


class WeatherReading(models.Model):
    class Source(models.TextChoices):
        AWS = "AWS", "Automatic weather station"
        MANUAL = "MANUAL", "Manual observation"

    station = models.ForeignKey("stations.Station", on_delete=models.CASCADE, related_name="weather_readings")
    recorded_at = models.DateTimeField(default=timezone.now, db_index=True)
    temperature_c = models.FloatField("temperature (°C)")
    wind_speed_kmh = models.FloatField("wind speed (km/h)")
    wind_direction_deg = models.PositiveSmallIntegerField("wind direction (°)", null=True, blank=True)
    pressure_hpa = models.FloatField("pressure (hPa)")
    humidity_pct = models.FloatField("humidity (%)", null=True, blank=True)
    visibility_km = models.FloatField("visibility (km)", null=True, blank=True)
    source = models.CharField(max_length=6, choices=Source.choices, default=Source.AWS)

    class Meta:
        ordering = ["-recorded_at"]
        unique_together = [("station", "recorded_at")]   # one reading per station per moment
        verbose_name = "weather reading"

    def __str__(self):
        return f"{self.station.code} {self.recorded_at:%d %b %H:%M} {self.temperature_c:.1f}°C"

    @property
    def ago(self):
        return time_ago(self.recorded_at)

    @property
    def wind_compass(self):
        """Wind direction in degrees -> N, NE, E ... NW."""
        if self.wind_direction_deg is None:
            return ""
        points = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
        return points[int((self.wind_direction_deg % 360) / 45 + 0.5) % 8]


class PowerReading(models.Model):
    station = models.ForeignKey("stations.Station", on_delete=models.CASCADE, related_name="power_readings")
    recorded_at = models.DateTimeField(default=timezone.now, db_index=True)
    generator_kw = models.FloatField("diesel generator (kW)", default=0)
    solar_kw = models.FloatField("solar (kW)", default=0)
    wind_kw = models.FloatField("wind turbine (kW)", default=0)
    load_kw = models.FloatField("station load (kW)", default=0)
    fuel_level_pct = models.FloatField("fuel tank level (%)")
    battery_pct = models.FloatField("battery charge (%)", null=True, blank=True)

    class Meta:
        ordering = ["-recorded_at"]
        unique_together = [("station", "recorded_at")]
        verbose_name = "power reading"

    def __str__(self):
        return f"{self.station.code} {self.recorded_at:%d %b %H:%M} load {self.load_kw:.0f} kW"

    @property
    def total_generation_kw(self):
        return self.generator_kw + self.solar_kw + self.wind_kw

    @property
    def ago(self):
        return time_ago(self.recorded_at)

    @property
    def fuel_colour(self):
        if self.fuel_level_pct <= 20:
            return "danger"
        if self.fuel_level_pct <= 40:
            return "warning"
        return "success"

    @property
    def renewable_pct(self):
        total = self.total_generation_kw
        return round((self.solar_kw + self.wind_kw) / total * 100, 1) if total else 0.0
