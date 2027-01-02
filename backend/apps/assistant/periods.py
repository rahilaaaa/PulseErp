"""Relative periods as exact dates. Weeks run Monday to Sunday."""
import calendar
from datetime import timedelta

from rest_framework import serializers

PERIODS = ("today", "tomorrow", "yesterday", "this_week", "next_week", "last_week",
           "this_month", "next_month", "last_month", "custom")


class PeriodArgs(serializers.Serializer):
    period = serializers.ChoiceField(PERIODS, required=False, help_text="Leave null unless the question names a period. Use custom with start and end for dates.")
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)

    def validate(self, attrs):
        start, end = attrs.get("start"), attrs.get("end")
        if (start or end) and attrs.get("period", "custom") != "custom":
            raise serializers.ValidationError("Use either a period or dates.")
        if attrs.get("period") == "custom" and not (start or end):
            raise serializers.ValidationError("Dates are needed.")
        if start or end:
            attrs["period"] = "custom"
            attrs["start"], attrs["end"] = start or end, end or start
            if attrs["end"] < attrs["start"]:
                raise serializers.ValidationError("The end date is before the start date.")
        return attrs


def _month(day):
    first = day.replace(day=1)
    return first, first.replace(day=calendar.monthrange(first.year, first.month)[1])


def resolve(period, today, start=None, end=None):
    if period == "custom":
        return start, end
    monday = today - timedelta(days=today.weekday())
    week = lambda offset: (monday + timedelta(weeks=offset), monday + timedelta(weeks=offset, days=6))
    first, last = _month(today)
    return {
        "today": (today, today),
        "tomorrow": (today + timedelta(days=1),) * 2,
        "yesterday": (today - timedelta(days=1),) * 2,
        "this_week": week(0), "next_week": week(1), "last_week": week(-1),
        "this_month": (first, last),
        "next_month": _month(last + timedelta(days=1)),
        "last_month": _month(first - timedelta(days=1)),
    }[period]


def period_of(args, today, default=""):
    """(start, end) for validated PeriodArgs, or (None, None) when no period applies."""
    period = args.get("period") or default
    return resolve(period, today, args.get("start"), args.get("end")) if period else (None, None)
