from django import forms

from .models import Equipment, Incident


class EquipmentForm(forms.ModelForm):
    class Meta:
        model = Equipment
        fields = [
            "station", "name", "kind", "serial_number", "status", "commissioned_on",
            "last_serviced_on", "service_interval_days", "notes",
        ]
        widgets = {
            "commissioned_on": forms.DateInput(attrs={"type": "date"}),
            "last_serviced_on": forms.DateInput(attrs={"type": "date"}),
        }


class IncidentForm(forms.ModelForm):
    class Meta:
        model = Incident
        fields = ["station", "title", "category", "severity", "status", "reported_at", "description", "action_taken"]
        widgets = {"reported_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")}
