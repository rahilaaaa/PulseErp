"""Company-local dates for Project Management.

Every "today", overdue, upcoming or reminder-window decision uses the
company's IANA timezone, never the server's TIME_ZONE. Due dates are plain
dates, so the only conversion is the current instant into company-local date.
"""

from datetime import timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.utils import timezone
from rest_framework.exceptions import ValidationError


UPCOMING_WINDOW_DAYS = 7


def company_zone(company):
    try:
        return ZoneInfo(company.timezone)
    except (ZoneInfoNotFoundError, ValueError, AttributeError) as exc:
        raise ValidationError({"company": "The company timezone is invalid."}) from exc


def company_today(company, now=None):
    instant = now or timezone.now()
    return timezone.localtime(instant, company_zone(company)).date()


def upcoming_window_end(today):
    return today + timedelta(days=UPCOMING_WINDOW_DAYS)
