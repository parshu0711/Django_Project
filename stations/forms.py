from django import forms

from .models import SitRep, Station


class StationForm(forms.ModelForm):
    class Meta:
        model = Station
        fields = [
            "name", "code", "status", "region", "latitude", "longitude", "established",
            "capacity_winter", "capacity_summer", "communications", "description",
        ]


class SitRepForm(forms.ModelForm):
    class Meta:
        model = SitRep
        fields = [
            "station", "report_date", "overall_status", "personnel_on_station", "weather_summary",
            "activities", "issues", "requests_to_hq",
        ]
        widgets = {"report_date": forms.DateInput(attrs={"type": "date"})}
