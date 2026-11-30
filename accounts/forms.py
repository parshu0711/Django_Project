from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from stations.models import Station

from .roles import LEADER, OPERATOR


class LoginForm(forms.Form):
    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput)


class SignUpForm(UserCreationForm):
    """
    Django's own sign-up form (username + password twice, with its password rules), plus the
    details HQ needs to approve the request.
    """

    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    station = forms.ModelChoiceField(
        queryset=Station.objects.exclude(status=Station.Status.INACTIVE),   # no decommissioned stations
        empty_label="Choose your station",
    )
    # only these two can be requested; administrators are created by HQ
    role = forms.ChoiceField(label="Requested role", choices=[(LEADER, LEADER), (OPERATOR, OPERATOR)])
    phone = forms.CharField(label="Phone / sat-phone (optional)", max_length=30, required=False)

    class Meta:
        model = User
        fields = ["first_name", "last_name", "username", "email"]

    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email


class ApproveForm(forms.Form):
    """What HQ picks when approving an account request."""

    role = forms.ChoiceField(choices=[(LEADER, LEADER), (OPERATOR, OPERATOR)])
    station = forms.ModelChoiceField(queryset=Station.objects.all())
