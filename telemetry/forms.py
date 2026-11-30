from django import forms

from .models import PowerReading, WeatherReading


class WeatherReadingForm(forms.ModelForm):
    class Meta:
        model = WeatherReading
        fields = [
            "station", "recorded_at", "temperature_c", "wind_speed_kmh", "wind_direction_deg",
            "pressure_hpa", "humidity_pct", "visibility_km", "source",
        ]
        widgets = {"recorded_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")}


class PowerReadingForm(forms.ModelForm):
    class Meta:
        model = PowerReading
        fields = ["station", "recorded_at", "generator_kw", "solar_kw", "wind_kw", "load_kw", "fuel_level_pct", "battery_pct"]
        widgets = {"recorded_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")}
