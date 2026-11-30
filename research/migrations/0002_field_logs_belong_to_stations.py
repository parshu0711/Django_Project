"""Research projects are removed: each field log now belongs directly to a station (its project's)."""
import django.db.models.deletion
from django.db import migrations, models


def station_from_project(apps, schema_editor):
    FieldLog = apps.get_model("research", "FieldLog")
    for log in FieldLog.objects.select_related("project"):
        log.station_id = log.project.station_id
        log.save(update_fields=["station"])


def project_from_station(apps, schema_editor):
    """Reverse: recreate one placeholder project per station so the logs can point at it again."""
    FieldLog = apps.get_model("research", "FieldLog")
    Project = apps.get_model("research", "Project")
    for station_id in FieldLog.objects.values_list("station_id", flat=True).distinct():
        project, _ = Project.objects.get_or_create(
            code=f"LOGS-{station_id}", defaults={"title": "Field logs", "station_id": station_id,
                                                 "principal_investigator": "—"},
        )
        FieldLog.objects.filter(station_id=station_id).update(project=project)


class Migration(migrations.Migration):

    dependencies = [
        ("research", "0001_initial"),
        ("stations", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="fieldlog",
            name="station",
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.CASCADE, related_name="field_logs",
                to="stations.station",
            ),
        ),
        migrations.AlterField(            # nullable while the reverse step re-links logs to projects
            model_name="fieldlog",
            name="project",
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.CASCADE, related_name="logs",
                to="research.project",
            ),
        ),
        migrations.RunPython(station_from_project, project_from_station),
        migrations.AlterField(
            model_name="fieldlog",
            name="station",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE, related_name="field_logs", to="stations.station",
            ),
        ),
        migrations.RemoveField(model_name="fieldlog", name="project"),
        migrations.DeleteModel(name="Project"),
    ]
