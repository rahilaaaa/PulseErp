from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("pulse_plugin_project_management", "0010_comment_attachment_scanning")]

    operations = [
        migrations.RemoveIndex(model_name="tasksubmissionattachment", name="pm_attach_scan_due_idx"),
        migrations.RemoveIndex(model_name="taskcommentattachment", name="pm_comment_scan_due_idx"),
        migrations.RemoveField(model_name="tasksubmissionattachment", name="content_sha256"),
        migrations.RemoveField(model_name="tasksubmissionattachment", name="scan_status"),
        migrations.RemoveField(model_name="tasksubmissionattachment", name="scan_attempts"),
        migrations.RemoveField(model_name="tasksubmissionattachment", name="scan_next_attempt_at"),
        migrations.RemoveField(model_name="tasksubmissionattachment", name="scan_completed_at"),
        migrations.RemoveField(model_name="tasksubmissionattachment", name="scan_error"),
        migrations.RemoveField(model_name="tasksubmissionattachment", name="scan_engine"),
        migrations.RemoveField(model_name="taskcommentattachment", name="content_sha256"),
        migrations.RemoveField(model_name="taskcommentattachment", name="scan_status"),
        migrations.RemoveField(model_name="taskcommentattachment", name="scan_attempts"),
        migrations.RemoveField(model_name="taskcommentattachment", name="scan_next_attempt_at"),
        migrations.RemoveField(model_name="taskcommentattachment", name="scan_completed_at"),
        migrations.RemoveField(model_name="taskcommentattachment", name="scan_error"),
        migrations.RemoveField(model_name="taskcommentattachment", name="scan_engine"),
    ]
