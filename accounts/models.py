from django.contrib.auth.models import User
from django.db import models


class Profile(models.Model):
    """
    Extra details for a user. We use Django's built-in User model for the username, name,
    email and password, and keep the station details here, linked one-to-one.

    A user's role is the Group they belong to: "Administrator", "Station Leader" or "Operator"
    (see accounts/roles.py).
    """

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    station = models.ForeignKey(
        "stations.Station", on_delete=models.SET_NULL, null=True, blank=True, related_name="staff",
        help_text="Leave empty for administrators at NCPOR HQ, who see every station.",
    )
    phone = models.CharField("phone / sat-phone", max_length=30, blank=True)
    pending_approval = models.BooleanField(
        default=False, help_text="Signed up and waiting for HQ to approve the account.",
    )

    def __str__(self):
        return f"Profile of {self.user.username}"
