from django import forms

from .models import FieldLog


class FieldLogForm(forms.ModelForm):
    class Meta:
        model = FieldLog
        fields = ["station", "log_date", "location", "activity", "data_collected"]
        widgets = {"log_date": forms.DateInput(attrs={"type": "date"})}
