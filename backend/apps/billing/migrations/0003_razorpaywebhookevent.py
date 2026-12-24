from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("billing", "0002_companymodulesubscription_subscriptionpayment_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="RazorpayWebhookEvent",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("event_id", models.CharField(max_length=150, unique=True)),
                ("event_type", models.CharField(max_length=100)),
                ("payload", models.JSONField(default=dict)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("received", "Received"),
                            ("processing", "Processing"),
                            ("processed", "Processed"),
                            ("ignored", "Ignored"),
                            ("failed", "Failed"),
                        ],
                        db_index=True,
                        default="received",
                        max_length=12,
                    ),
                ),
                ("error", models.TextField(blank=True)),
                ("processed_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "db_table": "razorpay_webhook_events",
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="razorpaywebhookevent",
            index=models.Index(
                fields=["event_type", "status"],
                name="razorpay_event_type_status_idx",
            ),
        ),
        migrations.AddIndex(
            model_name="razorpaywebhookevent",
            index=models.Index(
                fields=["created_at"],
                name="razorpay_event_created_idx",
            ),
        ),
    ]
