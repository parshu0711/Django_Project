from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Platform user. Three human roles form a ladder, Operator < Station Leader < Administrator;
    accounts/permissions.py says which rank each action needs. Administrators see every station,
    everyone else only their own. SENSOR is a hidden machine role for API telemetry uploads.
    """

    class Role(models.TextChoices):
        HQ_ADMIN = "HQ_ADMIN", "Administrator (NCPOR HQ)"
        STATION_LEADER = "STATION_LEADER", "Station Leader"
        OPERATOR = "OPERATOR", "Operator"
        SENSOR = "SENSOR", "Sensor / gateway (API only)"

    # Rank on the permission ladder. A user may do anything that needs their rank or lower.
    RANKS = {Role.HQ_ADMIN: 3, Role.STATION_LEADER: 2, Role.OPERATOR: 1, Role.SENSOR: 0}

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.OPERATOR)
    station = models.ForeignKey(
        "stations.Station",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="staff",
        help_text="Leave empty for HQ staff who oversee all stations.",
    )
    phone = models.CharField("phone / sat-phone", max_length=30, blank=True)
    pending_approval = models.BooleanField(
        default=False,
        help_text="Created through the sign-up page and waiting for HQ to approve it. Stays inactive until then.",
    )

    # Roles a person may request on the sign-up page. Administrator and sensor accounts are
    # only ever created by HQ, so they can't be self-assigned.
    SIGNUP_ROLES = (Role.STATION_LEADER, Role.OPERATOR)
    # The roles people hold (sensor accounts are machines and are never listed or offered).
    HUMAN_ROLES = (Role.HQ_ADMIN, Role.STATION_LEADER, Role.OPERATOR)

    class Meta:
        ordering = ["first_name", "last_name"]

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def is_hq(self):
        return self.is_superuser or self.role == self.Role.HQ_ADMIN

    @property
    def rank(self):
        """3 = Administrator, 2 = Station Leader, 1 = Operator, 0 = sensor."""
        if self.is_superuser:
            return 3
        return self.RANKS.get(self.role, 0)

    @property
    def can_manage(self):
        """Station Leader or Administrator: may change any record at their station(s)."""
        return self.rank >= 2

    @property
    def is_sensor(self):
        """Machine account for a station gateway: may only upload telemetry through the API."""
        return self.role == self.Role.SENSOR and not self.is_superuser

    @property
    def can_view_medical(self):
        """Medical records are confidential: station leaders and administrators only."""
        return self.can_manage
