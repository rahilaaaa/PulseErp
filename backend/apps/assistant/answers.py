"""Small builders for what a tool returns. All text here is written by Pulse, never by the model."""

MAX_ROWS = 10


def list_card(rows, total, page=""):
    """rows: [{title, detail, badge?, target?}], already limited to MAX_ROWS."""
    return {"kind": "list", "rows": rows, "total": total, "page": page}


def stats_card(items, page=""):
    return {"kind": "stats", "items": [{"label": label, "value": str(value)} for label, value in items], "page": page}


def steps_card(title, steps=(), page=""):
    return {"kind": "steps", "title": title, "steps": list(steps), "page": page}


def notice(text, tone="info"):
    return {"kind": "notice", "tone": tone, "text": text}


def target(kind, pk):
    return {"type": kind, "id": str(pk)}


def answer(message, *, scope="", cards=(), args=None):
    """args replaces the tool's arguments for follow-up questions, for example a name with its record ID."""
    return {"message": message, "scope": scope, "cards": list(cards), "args": args}


def ask(arg, prompt, options):
    """Ask the user to choose a value for one argument. options: [(label, value)]"""
    return {"ask": arg, "message": prompt, "options": options}


def plural(count, noun):
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def day(value):
    return f"{value.day} {value:%b %Y}" if value else "No date"


def span(start, end):
    return day(start) if start == end else f"{day(start)} – {day(end)}"
