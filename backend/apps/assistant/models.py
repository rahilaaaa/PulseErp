from django.db import models


class AIToolExecution(models.Model):
    """One question: what ran and what it cost. Never the question or the answer."""

    company_id = models.BigIntegerField()
    user_id = models.BigIntegerField()
    membership_id = models.BigIntegerField()
    request_id = models.UUIDField(unique=True)
    intent = models.CharField(max_length=32, blank=True, default="")
    tool = models.CharField(max_length=64, blank=True, default="")
    outcome = models.CharField(max_length=32, blank=True, default="")
    provider = models.CharField(max_length=32, blank=True, default="")
    model = models.CharField(max_length=64, blank=True, default="")
    latency_ms = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True, db_index=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)

    class Meta:
        indexes = [
            models.Index(fields=["company_id", "created"], name="ai_exec_company_created_idx"),
            models.Index(fields=["user_id", "created"], name="ai_exec_user_created_idx"),
        ]


class AIAuditLog(models.Model):
    execution = models.ForeignKey(AIToolExecution, on_delete=models.SET_NULL, null=True)
    company_id = models.BigIntegerField()
    user_id = models.BigIntegerField()
    membership_id = models.BigIntegerField(null=True)
    tool = models.CharField(max_length=64, blank=True, default="")
    outcome = models.CharField(max_length=32)
    created = models.DateTimeField(auto_now_add=True, db_index=True)


class AICompanyAccess(models.Model):
    """Assistant access for one company. When present it replaces PULSE_AI_COMPANIES for that company."""

    company_id = models.BigIntegerField(unique=True)
    enabled = models.BooleanField(default=False)
    monthly_budget_usd = models.DecimalField(max_digits=8, decimal_places=2, default=10)

    class Meta:
        verbose_name = "assistant company access"
        verbose_name_plural = "assistant company access"
