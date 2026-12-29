"""Hide emails, links, dates, numbers, codes and recognised names before a question leaves Pulse."""
import re
from datetime import date

from django.db.models import F, Q, Value
from django.db.models.functions import Length

from apps.memberships.models import CompanyMembership

BLOCKED = re.compile(
    r"\b(salar(?:y|ies)|payroll|pay\s?slips?|pay\s?checks?|compensation|wages?|ctc|bonus(?:es)?|"
    r"incentives?|bank (?:account|details)|passwords?|passcode)\b", re.I)

# Ordinary question words. On their own they are never treated as part of a record name.
COMMON = frozenset("""
a about above accept access active add after all also am an and annual another any anyone app apply approval approvals approve
approved are as ask assign assigned at attendance available away balance be because been before being below between board both
but by calendar can cancel cancelled casual change changes check checked client clients closed code come comments companies company
complete completed could count create current daily data date dates day days deadline deadlines department departments
description design designation detail details did display do document does doing done down due during each earned edit employee
employees end ended everyone explain file files find finish finished first for from get give go going had half has have he help her
here high him his history hold holiday holidays hour hours how i if in info information internal is it items its job join just know
last late later leave leaves left less let like list location log low made make manage management manager many me medium meeting
member members missing module modules month monthly more most much must my need new next no not note notes now number of office off
old on one ones only open or order other our out outstanding over overdue overview own page paid pending people permission
permissions person personal planned please policy present previous priorities priority profile progress project projects public
quarter quick rejected remaining report reports request requests required review reviewed reviewer reviews right role roles same say
schedule see send set settings she should show sick since so some staff start started status still submission submissions submit
submitted summary support system take task tasks team teams tell test than that the their them then there these they this those
through till time title to today together tomorrow too total track training type under unfinished until up upcoming update updates
urgent us use user users using view want was way we week weekly weeks were what when where which while who whose why with work
worked working would year years yes yesterday yet you your
""".split())

MONTHS = {name: number for number, names in enumerate((
    "jan january", "feb february", "mar march", "apr april", "may", "jun june", "jul july", "aug august",
    "sep sept september", "oct october", "nov november", "dec december"), 1) for name in names.split()}
_MONTH = "(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + ")"
_ISO = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_SLASH = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b")
_DAY_MONTH = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH + r"\b\.?(?:,?\s+(\d{4})\b)?", re.I)
_MONTH_DAY = re.compile(r"\b" + _MONTH + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(\d{4})\b)?", re.I)
_EMAIL = re.compile(r"[^\s<>@,;]+@[^\s<>@,;]+")
_LINK = re.compile(r"\b(?:https?://|www\.)\S+", re.I)
_CODE = re.compile(r"\b[a-z]+(?:[-_/][a-z]*)*[-_/]?\d[\w/-]*", re.I)
_NUMBER = re.compile(r"\d(?:[\d,.:]*\d)?")
_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")
_SLOT = re.compile(r"\[[A-Z]+(?:_[A-Z0-9]+)+\]")


def _date(year, month, day):
    try:
        return date(int(year), int(month), int(day)).isoformat()
    except ValueError:
        return None


def _dates(text, today):
    for match in _ISO.finditer(text):
        yield match, _date(*match.groups())
    for match in _SLASH.finditer(text):
        yield match, _date(match[3], match[2], match[1])
    for match in _DAY_MONTH.finditer(text):
        yield match, _date(match[3] or today.year, MONTHS[match[2].lower()], match[1])
    for match in _MONTH_DAY.finditer(text):
        yield match, _date(match[3] or today.year, MONTHS[match[1].lower()], match[2])


def _stem(word):
    return re.sub(r"['’]s$", "", word.lower())


def match_names(text, rows, *fields, whole=False):
    """Parts of `text` that name one of `rows`: whole names, or their distinctive words.

    `whole` matches complete values only, for titles made of everyday words.
    """
    found = [(match, _stem(match[0])) for match in _WORD.finditer(text)]
    distinctive = sorted({word for _, word in found if word not in COMMON and len(word) > 1})
    where = Q()
    for name in fields:
        rows = rows.annotate(**{f"_{name.replace('__', '_')}_length": Length(name)})
        where |= Q(_question__icontains=F(name), **{f"_{name.replace('__', '_')}_length__gt": 1})
        if distinctive and not whole:
            where |= Q(**{f"{name}__iregex": r"\m(" + "|".join(distinctive) + r")\M"})
    parts = set()
    for values in rows.annotate(_question=Value(text)).filter(where).values_list(*fields).distinct():
        for value in (" ".join(filter(None, values)), *values):
            if value and len(value) > 1:
                parts.update(match[0] for match in re.finditer(r"(?<!\w)" + re.escape(value) + r"(?!\w)", text, re.I)
                             if _stem(match[0]) not in COMMON)
        if whole:
            continue
        words = {word.lower() for value in values if value for word in _WORD.findall(value)}
        run = []
        for match, word in [*found, (None, "")]:
            if match and word in words and (not run or not text[run[-1][0].end():match.start()].strip(" -&'’s")):
                run.append((match, word))
                continue
            if any(item not in COMMON for _, item in run):
                end = run[-1][0].start() + len(run[-1][1])
                parts.add(text[run[0][0].start():end])
            run = [(match, word)] if match and word in words else []
    return sorted(parts)


def _names(ctx, text):
    from .registry import catalog

    if len(ctx.company.name) > 1:
        yield "COMPANY", ctx.company.name
    members = CompanyMembership.objects.filter(company=ctx.company)
    for part in match_names(text, members, "user__first_name", "user__last_name"):
        yield "PERSON", part
    for finder, module in catalog().finders:
        if module in ctx.modules:
            yield from finder(ctx.company, text)


def mask(ctx, text):
    """Return (masked text, {placeholder: original value}). Dates are restored as ISO dates."""
    text = text.replace("[", "(").replace("]", ")")
    spans = []

    def claim(start, end, kind, value):
        if value is not None and all(end <= taken[0] or start >= taken[1] for taken in spans):
            spans.append((start, end, kind, value))

    for kind, pattern in (("EMAIL", _EMAIL), ("LINK", _LINK)):
        for match in pattern.finditer(text):
            claim(*match.span(), kind, match[0])
    # Whole names first, so a name that contains a number or a month stays in one piece.
    for kind, part in sorted(set(_names(ctx, text)), key=lambda item: (-len(item[1]), item)):
        for match in re.finditer(r"(?<!\w)" + re.escape(part) + r"(?!\w)", text, re.I):
            inside_date = part.lower() in MONTHS and any(
                found.start() <= match.start() < found.end() and value for found, value in _dates(text, ctx.today))
            if not inside_date:
                claim(*match.span(), kind, match[0])
    for match, value in _dates(text, ctx.today):
        claim(*match.span(), "DATE", value)
    for kind, pattern in (("CODE", _CODE), ("NUMBER", _NUMBER)):
        for match in pattern.finditer(text):
            claim(*match.span(), kind, match[0])

    slots, known, counts, pieces, at = {}, {}, {}, [], 0
    for start, end, kind, value in sorted(spans):
        slot = known.get((kind, value.lower()))
        if slot is None:
            counts[kind] = counts.get(kind, 0) + 1
            slot = known[(kind, value.lower())] = f"[{kind}_{counts[kind]}]"
            slots[slot] = value
        pieces += [text[at:start], slot]
        at = end
    return "".join([*pieces, text[at:]]), slots


def unmask(args, slots):
    """Put the original values back. An unknown placeholder means the reply cannot be trusted."""
    def restore(match):
        if match[0] not in slots:
            raise ValueError("Unknown placeholder")
        return slots[match[0]]

    return {key: _SLOT.sub(restore, value) if isinstance(value, str) else value for key, value in args.items()}
