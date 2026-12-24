import django.db.models.deletion
import pulse_plugin_project_management.evidence
import pulse_plugin_project_management.storage
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pulse_plugin_project_management", "0008_evidence_scan_state")]

    operations = [
        migrations.CreateModel(
            name="TaskCommentAttachment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("evidence_type", models.CharField(choices=[("image", "Image"), ("document", "Document"), ("video", "Video")], max_length=16)),
                ("file", models.FileField(storage=pulse_plugin_project_management.storage.PrivateEvidenceStorage(), upload_to=pulse_plugin_project_management.evidence.comment_attachment_upload_to)),
                ("original_filename", models.CharField(max_length=255)),
                ("validated_content_type", models.CharField(max_length=120)),
                ("file_size", models.PositiveBigIntegerField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("comment", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="attachments", to="pulse_plugin_project_management.taskcomment")),
            ],
            options={"db_table": "pm_task_comment_attachments", "ordering": ["created_at", "pk"]},
        ),
    ]
