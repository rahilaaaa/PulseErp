"""One conversation turn: from a question or a selected option to an answer."""
import re

from django.conf import settings
from django.http import Http404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from . import help as guidance
from . import limits, periods, provider
from .answers import answer, list_card, notice
from .context import build_ctx, read, sign
from .privacy import BLOCKED, mask, unmask
from .registry import available_tools, catalog, schema

ORDINALS = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth")
_ORDINAL = re.compile(r"(?:open|show|view)(?: me)?(?: the)? (?:number )?(" + "|".join(ORDINALS) + r"|10|[1-9])(?:st|nd|rd|th)?"
                      r"(?: (?:one|task|project|employee|item|result|row))?")
_OPEN = re.compile(r"(?:open|go to|take me to|navigate to|where is|where can i find) (.+)")
_HOW = re.compile(r"\b(?:how|help|steps?|guide|explain|instructions?|way to|where (?:do|can|should) i)\b")
_ACTION = re.compile(r"(?:please |can you |could you |i (?:want|need|would like) to )*"
                     r"(?:invite|create|add|assign|reassign|submit|apply|approve|reject|request|check (?:in|out)|install|change|update)\b")
_GREETING = re.compile(r"(?:hi|hello|hey|good (?:morning|afternoon|evening))(?: pulse| there)?")
_FOLLOW_UP = re.compile(r"(?:and |what about |how about |and what about )*(?:for |in )?("
                        + "|".join(name.replace("_", " ") for name in periods.PERIODS if name != "custom") + ")")

UNSUPPORTED = ("I can’t answer that. Try a suggested question, ask about one thing at a time, "
               "or ask how to do something in Pulse.")
NO_ACCESS = "That isn’t available with your current access."


class AccessChanged(Exception):
    """The tool this conversation was using is no longer available to the caller."""


def suggestions(ctx):
    """Two rounds over the caller's tools, so every module is represented."""
    prompts = [(tool.name, tool.prompts) for tool in available_tools(ctx).values() if tool.prompts]
    picked = [(name, items[index]) for index in range(2) for name, items in prompts if index < len(items)]
    return [{"label": label, "choice": sign(ctx, "choice", {"tool": name, "args": args})}
            for name, (label, args) in picked[:8]]


def take_turn(request, ctx, *, state, text, choice, run):
    """Return the response body. `run` records what happened; it never stores the question."""
    try:
        result, tool, args = _choose(request, ctx, state, text, choice, run)
    except AccessChanged:
        run.outcome = "access_changed"
        result, tool, args = answer("Your access has changed. Earlier results were cleared."), None, {}
        return {**_body(ctx, result, None), "reset": True}
    except (PermissionDenied, NotFound, Http404):
        run.outcome = "denied"
        result, tool, args = answer(NO_ACCESS), None, {}
    if run.outcome == "error":
        run.outcome = "success"
    if "ask" in result:
        choices = [{"label": label, "choice": sign(ctx, "choice", {"tool": tool, "args": _plain({**args, result["ask"]: value})})}
                   for label, value in result["options"]]
        return {**_body(ctx, result, None), "choices": choices}
    used = result["args"] if result["args"] is not None else args
    return _body(ctx, result, {"tool": tool, "args": _plain(used)} if tool and not tool.startswith("core.") and _storable(ctx, tool, used) else None)


def _body(ctx, result, last):
    cards = result.get("cards", [])
    refs = [row["target"] for card in cards if card["kind"] == "list" for row in card["rows"] if row.get("target")]
    rows = sum(len(card["rows"]) for card in cards if card["kind"] == "list")
    # A position is only usable when every displayed row can be opened.
    state = {"last": last, "refs": refs if len(refs) == rows else []}
    return {
        "message": result["message"], "scope": result.get("scope", ""), "as_of": timezone.now().isoformat(),
        "timezone": ctx.company.timezone, "cards": cards, "choices": [], "context": sign(ctx, "context", state),
    }


def _choose(request, ctx, state, text, choice, run):
    """Return (result, tool name, arguments)."""
    if choice is not None:
        picked = read(ctx, "choice", choice)
        return _execute(ctx, picked["tool"], picked["args"], run)

    last = state.get("last")
    if last and last["tool"] not in available_tools(ctx):
        raise AccessChanged()
    question = re.sub(r"\s+", " ", text.lower()).strip(" ?.!")

    if BLOCKED.search(question):
        run.outcome = "blocked"
        return answer("Salary, payroll, bank and password information is not available here."), None, {}
    if _GREETING.fullmatch(question):
        return answer("Hi! Ask me about your work, or how to do something in Pulse."), None, {}
    for name, tool in available_tools(ctx).items():
        for label, args in tool.prompts:
            if question == label.lower().strip(" ?.!"):
                return _execute(ctx, name, args, run)
    ordinal = _ORDINAL.fullmatch(question)
    if ordinal:
        return _open_reference(ctx, state, ordinal[1]), None, {}
    opening = _OPEN.fullmatch(question)
    page = opening and guidance.find_page(ctx, opening[1])
    if page:
        return _execute(ctx, "core.open_page", {"page": page}, run)
    if _HOW.search(question) or _ACTION.match(question):
        article = guidance.find_article(ctx, question)
        if article:
            return _execute(ctx, "core.help", {"article": article.id}, run)
    follow_up = _FOLLOW_UP.fullmatch(question)
    if follow_up and last and "period" in available_tools(ctx)[last["tool"]].args().fields:
        args = {key: value for key, value in last["args"].items() if key not in ("start", "end")}
        return _execute(ctx, last["tool"], {**args, "period": follow_up[1].replace(" ", "_")}, run)
    return _ask_provider(request, ctx, text, last, run)


def _ask_provider(request, ctx, text, last, run):
    if not provider.configured():
        run.outcome = "unsupported"
        return answer("I didn’t recognise that question. Try a suggested question, or ask how to do something in Pulse."), None, {}
    if not limits.within_budget(ctx):
        run.outcome = "budget"
        return answer("Free-text questions are paused because this month’s AI budget is used. "
                      "Suggested questions still work."), None, {}
    offered = available_tools(ctx)
    masked, slots = mask(ctx, text)
    previous = None
    if last:
        previous, hidden = _mask_last(offered[last["tool"]], last)
        slots = {**slots, **hidden}
    run.provider, run.model = settings.PULSE_AI_PROVIDER, settings.PULSE_AI_MODEL
    try:
        plan = provider.plan(masked, [schema(tool) for tool in offered.values()], previous)
    except provider.ProviderError:
        run.outcome = "provider_error"
        raise
    run.input_tokens, run.output_tokens = plan.input_tokens, plan.output_tokens
    if plan.tool is None:
        run.outcome = "unsupported"
        return answer(UNSUPPORTED), None, {}
    # Access may have been removed while the provider was answering.
    ctx = build_ctx(request)
    if not limits.enabled(ctx):
        raise PermissionDenied()
    if plan.tool not in available_tools(ctx):
        raise AccessChanged()
    try:
        # Record IDs only ever come from signed tokens, never from the model.
        if any(isinstance(value, str) and value.startswith("id:") for value in plan.args.values()):
            raise ValueError("Unexpected record ID")
        args = unmask(plan.args, slots)
        _validated(available_tools(ctx)[plan.tool], args)
    except (ValueError, ValidationError):
        run.outcome = "invalid_plan"
        return answer(UNSUPPORTED), None, {}
    return _execute(ctx, plan.tool, args, run)


def _validated(tool, args):
    form = tool.args(data=args)
    if set(args) - set(form.fields):
        raise ValidationError("Unknown argument.")
    form.is_valid(raise_exception=True)
    return dict(form.validated_data)


def _execute(ctx, name, args, run):
    tool = available_tools(ctx).get(name)
    if tool is None:
        raise AccessChanged()
    run.tool = name
    args = _validated(tool, args)
    return tool.run(ctx, args), name, args


def _open_reference(ctx, state, position):
    refs = state.get("refs") or []
    index = ORDINALS.index(position) if position in ORDINALS else int(position) - 1
    if index >= len(refs):
        return answer("Choose an item from the latest list first.")
    record = refs[index]
    opener, module = catalog().records.get(record["type"], (None, ""))
    row = opener(ctx, record["id"]) if opener and module in ctx.modules else None
    if row is None:
        return answer("That item is no longer available to you.", cards=[notice("Ask again to refresh the list.")])
    return answer("Here is the item you asked for.", cards=[list_card([row], 1)])


def _plain(args):
    return {key: value.isoformat() if hasattr(value, "isoformat") else value for key, value in args.items()}


def _storable(ctx, tool, args):
    """Typed names are never kept in a token: only options, dates and record IDs."""
    fields = available_tools(ctx)[tool].args().fields
    return all(not isinstance(value, str) or isinstance(fields[key], serializers.ChoiceField) or value.startswith("id:")
               for key, value in args.items())


def _mask_last(tool, last):
    """Earlier options for the provider, with record IDs and dates hidden."""
    fields, args, slots = tool.args().fields, {}, {}
    for key, value in last["args"].items():
        if isinstance(value, str) and not isinstance(fields[key], serializers.ChoiceField):
            slot = f"[SAME_{key.upper()}]"
            slots[slot], value = value, slot
        args[key] = value
    return {"tool": last["tool"], "args": args}, slots
