"""
Email HQ and the station leader about serious incidents.

The views call email_incident() after saving an incident that is HIGH or CRITICAL, or that has
just been raised to HIGH / CRITICAL (an "escalation"). The automatic alert rules call it too.
"""
import logging

from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.db.models import Q
from django.utils import timezone

log = logging.getLogger(__name__)

SEVERITY_ORDER = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]


def is_escalation(old_severity, new_severity):
    """True when an incident moved up into HIGH or CRITICAL."""
    if new_severity not in ("HIGH", "CRITICAL"):
        return False
    return SEVERITY_ORDER.index(new_severity) > SEVERITY_ORDER.index(old_severity)


def email_incident(incident, escalated_from=None):
    # who gets it: administrators, and the leader of the station involved
    recipients = User.objects.filter(is_active=True).filter(
        Q(is_superuser=True)
        | Q(groups__name="Administrator")
        | Q(groups__name="Station Leader", profile__station=incident.station)
    ).exclude(email="")
    addresses = sorted(set(user.email for user in recipients))
    if not addresses:
        return

    subject = f"[PolarOps][{incident.severity}]"
    if escalated_from:
        subject += "[ESCALATED]"
    subject += f" {incident.station.name}: {incident.title}"

    severity = incident.get_severity_display()
    if escalated_from:
        severity += f" (escalated from {escalated_from.title()})"
    source = "Automatic sensor alert" if incident.auto_generated else (incident.reported_by or "Unknown")
    when = timezone.localtime(incident.reported_at).strftime("%d %b %Y %H:%M %Z")
    body = (
        f"Station:   {incident.station.name} ({incident.station.code})\n"
        f"Severity:  {severity}\n"
        f"Category:  {incident.get_category_display()}\n"
        f"Reported:  {when}\n"
        f"Source:    {source}\n\n"
        f"{incident.description}\n"
    )
    try:
        send_mail(subject, body, None, addresses)
        log.info("Incident alert email sent for %s to %d recipient(s)", incident, len(addresses))
    except Exception:
        # never lose an incident because the mail server or satellite link is down
        log.exception("Could not send incident alert email")
