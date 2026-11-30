from django.db import migrations, models

OLD_STATION_ROLES = ("SCIENTIST", "ENGINEER", "MEDICAL", "LOGISTICS")


def to_operator(apps, schema_editor):
    """Scientists, engineers, medical and logistics officers all become Operators."""
    User = apps.get_model("accounts", "User")
    User.objects.filter(role__in=OLD_STATION_ROLES).update(role="OPERATOR")


def from_operator(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.filter(role="OPERATOR").update(role="SCIENTIST")


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0004_user_pending_approval"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[
                    ("HQ_ADMIN", "Administrator (NCPOR HQ)"),
                    ("STATION_LEADER", "Station Leader"),
                    ("OPERATOR", "Operator"),
                    ("SENSOR", "Sensor / gateway (API only)"),
                ],
                default="OPERATOR",
                max_length=20,
            ),
        ),
        migrations.RunPython(to_operator, from_operator),
    ]
