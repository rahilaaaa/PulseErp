from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pulse_plugin_project_management", "0009_taskcommentattachment")]

    operations = [
        migrations.AddField(model_name="taskcommentattachment", name="content_sha256", field=models.CharField(blank=True, default="", max_length=64)),
        migrations.AddField(model_name="taskcommentattachment", name="scan_status", field=models.CharField(choices=[("pending", "Pending scan"), ("clean", "Clean"), ("infected", "Infected"), ("failed", "Scan failed")], default="clean", max_length=10)),
        migrations.AlterField(model_name="taskcommentattachment", name="scan_status", field=models.CharField(choices=[("pending", "Pending scan"), ("clean", "Clean"), ("infected", "Infected"), ("failed", "Scan failed")], default="pending", max_length=10)),
        migrations.AddField(model_name="taskcommentattachment", name="scan_attempts", field=models.PositiveSmallIntegerField(default=0)),
        migrations.AddField(model_name="taskcommentattachment", name="scan_next_attempt_at", field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name="taskcommentattachment", name="scan_completed_at", field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name="taskcommentattachment", name="scan_error", field=models.CharField(blank=True, default="", max_length=200)),
        migrations.AddField(model_name="taskcommentattachment", name="scan_engine", field=models.CharField(blank=True, default="", max_length=40)),
        migrations.AddIndex(model_name="taskcommentattachment", index=models.Index(fields=["scan_status", "scan_next_attempt_at"], name="pm_comment_scan_due_idx")),
    ]
