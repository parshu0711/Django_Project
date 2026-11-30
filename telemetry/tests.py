from datetime import timedelta

from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from core.testing import PolarTestCase
from operations.models import Incident

from .alerts import check_power, check_weather
from .models import PowerReading, WeatherReading


class WeatherAlertTests(PolarTestCase):
    def weather(self, **changes):
        data = {"station": self.mai, "temperature_c": -10, "wind_speed_kmh": 20, "pressure_hpa": 985}
        data.update(changes)
        return check_weather(WeatherReading.objects.create(**data))

    def test_calm_weather_raises_nothing(self):
        self.assertEqual(self.weather(), [])

    def test_high_and_critical_wind(self):
        self.assertEqual(self.weather(wind_speed_kmh=110)[0].severity, "HIGH")
        Incident.objects.all().delete()
        self.assertEqual(self.weather(wind_speed_kmh=160)[0].severity, "CRITICAL")

    def test_cold_and_whiteout(self):
        titles = [i.title for i in self.weather(temperature_c=-50, visibility_km=0.1)]
        self.assertEqual(titles, ["Extreme cold warning", "Whiteout conditions"])

    def test_alert_emails_hq(self):
        self.weather(wind_speed_kmh=120)
        self.assertIn("Blizzard", mail.outbox[0].subject)

    def test_same_alert_is_not_repeated_while_open(self):
        self.weather(wind_speed_kmh=120)
        self.assertEqual(self.weather(wind_speed_kmh=125, recorded_at=timezone.now() + timedelta(minutes=30)), [])
        self.assertEqual(Incident.objects.filter(auto_generated=True).count(), 1)

    def test_old_backlog_readings_do_not_alert(self):
        self.assertEqual(self.weather(wind_speed_kmh=150, recorded_at=timezone.now() - timedelta(hours=12)), [])

    @override_settings(POLAROPS_ALERTS={"WIND_KMH": 50, "TEMP_C": -45, "VISIBILITY_KM": 0.2, "FUEL_PCT": 20,
                                        "BATTERY_PCT": 15, "DEDUPE_HOURS": 6})
    def test_limits_come_from_settings(self):
        self.assertEqual(len(self.weather(wind_speed_kmh=60)), 1)


class PowerAlertTests(PolarTestCase):
    def power(self, **changes):
        data = {"station": self.mai, "fuel_level_pct": 60, "battery_pct": 80}
        data.update(changes)
        return check_power(PowerReading.objects.create(**data))

    def test_low_fuel_then_critical(self):
        self.assertEqual(self.power(fuel_level_pct=15)[0].severity, "HIGH")
        Incident.objects.all().delete()
        self.assertEqual(self.power(fuel_level_pct=8)[0].severity, "CRITICAL")

    def test_low_battery(self):
        self.assertEqual(self.power(battery_pct=10)[0].title, "Battery bank critically low")

    def test_renewable_share(self):
        reading = PowerReading(station=self.mai, generator_kw=60, solar_kw=30, wind_kw=10, fuel_level_pct=50)
        self.assertEqual(reading.renewable_pct, 40.0)


class ManualReadingTests(PolarTestCase):
    def test_operator_logs_a_reading_and_alerts_run(self):
        self.login(self.mai_operator)
        self.client.post(reverse("telemetry:weather_create"), {
            "station": self.mai.pk, "recorded_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
            "temperature_c": -12, "wind_speed_kmh": 130, "pressure_hpa": 970, "source": "MANUAL",
        })
        self.assertEqual(WeatherReading.objects.count(), 1)
        self.assertTrue(Incident.objects.filter(title="Blizzard / high-wind warning").exists())

    def test_one_reading_per_station_and_time(self):
        when = timezone.now().replace(second=0, microsecond=0)
        WeatherReading.objects.create(station=self.mai, recorded_at=when, temperature_c=-5, wind_speed_kmh=5,
                                      pressure_hpa=990)
        self.login(self.mai_operator)
        response = self.client.post(reverse("telemetry:weather_create"), {
            "station": self.mai.pk, "recorded_at": timezone.localtime(when).strftime("%Y-%m-%dT%H:%M"),
            "temperature_c": -6, "wind_speed_kmh": 6, "pressure_hpa": 989, "source": "MANUAL",
        })
        self.assertTrue(response.context["form"].errors)
