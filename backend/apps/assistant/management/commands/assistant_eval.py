"""Measure how well the configured model picks tools, using made-up questions only.

Run before choosing or changing a model. Without --send nothing leaves Pulse.
"""
import json
import time
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.assistant import help as guidance
from apps.assistant import provider
from apps.assistant.registry import catalog, schema

QUESTIONS = Path(__file__).resolve().parents[2] / "evaluation.txt"


def questions():
    """(question, expected tool or None, expected arguments) for every line of the file."""
    expected = None
    for line in QUESTIONS.read_text(encoding="utf-8").splitlines():
        if line.startswith(">"):
            tool, _, args = line[1:].strip().partition(" ")
            expected = (None if tool == "none" else tool), json.loads(args or "{}")
        elif line.strip() and not line.startswith("#"):
            yield line.strip(), *expected


def everything():
    """Every tool, as offered to a caller who holds every permission."""
    items = [*catalog().tools.values(), *catalog().articles]
    ctx = SimpleNamespace(
        permissions=frozenset(code for item in items for code in (*item.any_of, *getattr(item, "all_of", ()))),
        modules=frozenset(item.module for item in items),
    )
    ctx.has = lambda *codenames: bool(ctx.permissions.intersection(codenames))
    return {**{tool.name: tool for tool in guidance.tools(ctx)}, **catalog().tools}


def same(actual, expected):
    """Equal once options that mean the same thing are removed."""
    def plain(args):
        args = {key: value for key, value in args.items() if value not in (None, "", False)}
        if args.get("bucket") == "all" or (args.get("bucket") == "open" and args.get("period")):
            del args["bucket"]
        if args.get("start") or args.get("end"):
            args["period"] = "custom"
        return args

    return plain(actual) == plain(expected)


class Command(BaseCommand):
    help = "Check the configured AI model against made-up questions. Costs money only with --send."

    def add_arguments(self, parser):
        parser.add_argument("--send", action="store_true", help="Send the made-up questions to the configured provider.")
        parser.add_argument("--limit", type=int, help="Only the first N questions.")

    def handle(self, *, send, limit, **options):
        rows = list(questions())[:limit]
        tools = [schema(tool) for tool in everything().values()]
        if not send:
            self.stdout.write(f"{len(rows)} questions and {len(tools)} tools are ready. Nothing was sent. Add --send to run.")
            return
        if not provider.configured():
            raise CommandError("Set PULSE_AI_PROVIDER, PULSE_AI_MODEL and PULSE_AI_API_KEY first.")
        times, right, failed, inputs, outputs = [], 0, 0, 0, 0
        for question, tool, args in rows:
            started = time.monotonic()
            try:
                plan = provider.plan(question, tools)
            except provider.ProviderError as exc:
                failed += 1
                self.stdout.write(f"NO REPLY ({exc}): {question}")
                continue
            finally:
                times.append(time.monotonic() - started)
            inputs, outputs = inputs + plan.input_tokens, outputs + plan.output_tokens
            if plan.tool == tool and same(plan.args, args):
                right += 1
            else:
                self.stdout.write(f"WRONG: {question}\n  expected {tool} {args}\n  received {plan.tool} {plan.args}")
        cost = (inputs * settings.PULSE_AI_INPUT_PRICE + outputs * settings.PULSE_AI_OUTPUT_PRICE) / Decimal(1_000_000)
        slowest = sorted(times)[max(0, -(-len(times) * 95 // 100) - 1)]
        self.stdout.write(f"{settings.PULSE_AI_MODEL}: {right} of {len(rows)} right ({right / len(rows):.1%}, pass mark 95%), "
                          f"{failed} without a reply, 95% within {slowest:.1f}s (pass mark 3s), ${cost:.4f}")
