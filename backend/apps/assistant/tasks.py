from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from .models import AIAuditLog, AIToolExecution

# 31 days, not 30: the monthly budget needs every row of the longest month.
EXECUTION_DAYS = 31
AUDIT_DAYS = 90


@shared_task(name="apps.assistant.tasks.purge_assistant_records")
def purge_assistant_records():
    """Remove old usage and audit rows. Audit rows stay when their usage row is removed."""
    now = timezone.now()
    executions, _ = AIToolExecution.objects.filter(created__lt=now - timedelta(days=EXECUTION_DAYS)).delete()
    audits, _ = AIAuditLog.objects.filter(created__lt=now - timedelta(days=AUDIT_DAYS)).delete()
    return {"executions": executions, "audits": audits}
