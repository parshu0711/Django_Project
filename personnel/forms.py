from django import forms

from .models import Expedition, MedicalCheck, Member


class MemberForm(forms.ModelForm):
    class Meta:
        model = Member
        fields = [
            "full_name", "station", "expedition", "designation", "organisation", "team", "status",
            "blood_group", "emergency_contact", "arrival_date", "departure_date", "user",
        ]
        widgets = {
            "arrival_date": forms.DateInput(attrs={"type": "date"}),
            "departure_date": forms.DateInput(attrs={"type": "date"}),
        }


class ExpeditionForm(forms.ModelForm):
    class Meta:
        model = Expedition
        fields = ["code", "name", "start_date", "end_date", "leader", "notes"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }


class MedicalCheckForm(forms.ModelForm):
    class Meta:
        model = MedicalCheck
        fields = [
            "member", "checked_on", "bp_systolic", "bp_diastolic", "pulse", "spo2",
            "temperature_c", "weight_kg", "fit_for_duty", "notes",
        ]
        widgets = {"checked_on": forms.DateInput(attrs={"type": "date"})}
