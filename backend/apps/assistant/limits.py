"""Switches, rate limits, monthly budget and the usage and audit rows."""
import logging
import time
import uuid
from contextlib import contextmanager
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework.exceptions import APIException, Throttled

from .models import AIAuditLog, AICompanyAccess, AIToolExecution

logger = logging.getLogger(__name__)

USER_PER_MINUTE = 10
COMPANY_PER_MINUTE = 100


def enabled(ctx):
    if not settings.PULSE_AI_ENABLED:
        return False
    if settings.PULSE_AI_USERS and ctx.user.pk not in settings.PULSE_AI_USERS:
        return False
    access = AICompanyAccess.objects.filter(company_id=ctx.company.pk).first()
    return access.enabled if access else ctx.company.pk in settings.PULSE_AI_COMPANIES


def writes_enabled():
    return settings.PULSE_AI_WRITES


@contextmanager
def recorded(ctx):
    """Count this question, then save exactly one outcome for it, also when it fails."""
    now = timezone.now()
    minute = AIToolExecution.objects.filter(company_id=ctx.company.pk, created__gte=now - timedelta(minutes=1)).aggregate(
        company=Sum(1), user=Sum(1, filter=Q(user_id=ctx.user.pk)))
    if (minute["company"] or 0) >= COMPANY_PER_MINUTE or (minute["user"] or 0) >= USER_PER_MINUTE:
        raise Throttled(detail="You have asked many questions in a short time. Try again in a minute.")
    run = AIToolExecution.objects.create(
        company_id=ctx.company.pk, user_id=ctx.user.pk, membership_id=ctx.membership.pk,
        request_id=uuid.uuid4(), outcome="error",
    )
    started = time.monotonic()
    try:
        yield run
    except APIException as exc:
        if run.outcome == "error":
            run.outcome = str(exc.default_code)[:32]
        raise
    finally:
        run.latency_ms = int((time.monotonic() - started) * 1000)
        run.save()
        AIAuditLog.objects.create(
            execution=run, company_id=run.company_id, user_id=run.user_id, membership_id=run.membership_id,
            tool=run.tool, outcome=run.outcome,
        )


def spent(company_id):
    """US dollars used this calendar month (UTC), at the configured prices."""
    start = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    used = AIToolExecution.objects.filter(company_id=company_id, created__gte=start).aggregate(
        inputs=Sum("input_tokens"), outputs=Sum("output_tokens"))
    return ((used["inputs"] or 0) * settings.PULSE_AI_INPUT_PRICE
            + (used["outputs"] or 0) * settings.PULSE_AI_OUTPUT_PRICE) / Decimal(1_000_000)


def within_budget(ctx):
    access = AICompanyAccess.objects.filter(company_id=ctx.company.pk).first()
    budget = access.monthly_budget_usd if access else settings.PULSE_AI_MONTHLY_BUDGET
    used = spent(ctx.company.pk)
    if used >= budget * Decimal("0.8"):
        logger.warning("Assistant budget for company %s is at %.0f%%", ctx.company.pk, used * 100 / budget if budget else 100)
    return used < budget
