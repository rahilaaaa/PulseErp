"""Assistant tools declared by the core app and by plugins."""
import importlib
import logging
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from functools import lru_cache

from django.conf import settings
from rest_framework import serializers

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str                              # shown to the model
    args: type[serializers.Serializer]            # closed input; also produces the model schema
    any_of: tuple[str, ...]                       # early filter; services remain the authority
    run: Callable[..., dict]                      # run(ctx, args) -> answers.answer(...) or answers.ask(...)
    prompts: tuple[tuple[str, dict], ...] = ()    # suggested question and its arguments
    module: str = ""                              # plugin key, set when the plugin is loaded


@dataclass(frozen=True)
class Article:
    id: str
    title: str
    keywords: tuple[str, ...]                     # each entry matches when all of its words are present
    all_of: tuple[str, ...]
    any_of: tuple[str, ...]
    steps: tuple[str, ...]
    page: str
    labels: dict[str, tuple[str, ...]] = field(default_factory=dict)  # source file -> button texts it must contain
    module: str = ""


@dataclass
class Catalog:
    tools: dict[str, Tool] = field(default_factory=dict)
    articles: list[Article] = field(default_factory=list)
    pages: dict[str, tuple[str, str]] = field(default_factory=dict)   # id -> (label, plugin key)
    records: dict[str, tuple[Callable, str]] = field(default_factory=dict)  # type -> (open(ctx, id), plugin key)
    finders: list[tuple[Callable, str]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def _load_plugin(catalog, manifest):
    module = importlib.import_module(manifest.assistant_module)
    tools = {}
    prefixes = {tool.name.split(".")[0] for tool in module.TOOLS}
    taken = {name.split(".")[0] for name in catalog.tools} | {"core"}
    if len(prefixes) > 1 or prefixes & taken:
        raise ValueError("Tool names must share one prefix that no other module uses.")
    for tool in module.TOOLS:
        if tool.name in tools or "." not in tool.name:
            raise ValueError(f"Invalid or duplicate tool name '{tool.name}'.")
        schema(tool)
        tools[tool.name] = replace(tool, module=manifest.key)
    articles = [replace(article, module=manifest.key) for article in getattr(module, "HELP", ())]
    catalog.tools.update(tools)
    catalog.articles.extend(articles)
    catalog.pages.update({key: (label, manifest.key) for key, label in getattr(module, "PAGES", {}).items()})
    catalog.records.update({key: (opener, manifest.key) for key, opener in getattr(module, "RECORDS", {}).items()})
    if hasattr(module, "find_names"):
        catalog.finders.append((module.find_names, manifest.key))


@lru_cache(maxsize=1)
def catalog():
    """Load once, on first use, when every app is ready."""
    from . import help as core

    result = Catalog(articles=list(core.HELP), pages={key: (label, "") for key, label in core.PAGES.items()})
    for manifest in settings.PULSE_PLUGIN_REGISTRY.get_all_plugins():
        if not manifest.assistant_module:
            continue
        try:
            _load_plugin(result, manifest)
        except Exception as exc:
            # A faulty assistant module must not affect the plugin or the ERP.
            logger.exception("Assistant module for plugin %s was not loaded", manifest.key)
            result.errors.append(f"{manifest.key}: {type(exc).__name__}: {exc}")
    return result


def available_tools(ctx):
    """Tools this caller may use now, by module, switch and permission."""
    from . import help as core

    disabled = set(settings.PULSE_AI_DISABLED_TOOLS)
    tools = {tool.name: tool for tool in core.tools(ctx)}
    tools.update({
        name: tool for name, tool in catalog().tools.items()
        if tool.module in ctx.modules and ctx.permissions.intersection(tool.any_of)
    })
    return {
        name: tool for name, tool in tools.items()
        if name not in disabled and name.split(".")[0] not in disabled and (tool.module or "core") not in disabled
    }


def schema(tool):
    """JSON schema for a tool's arguments. Every field is required and nullable, as strict mode expects."""
    properties = {}
    for name, item in tool.args().fields.items():
        if isinstance(item, serializers.ChoiceField):
            spec = {"type": ["string", "null"], "enum": [*item.choices, None]}
        elif isinstance(item, serializers.BooleanField):
            spec = {"type": ["boolean", "null"]}
        elif isinstance(item, serializers.DateField):
            spec = {"type": ["string", "null"], "description": "A date placeholder from the question, such as [DATE_1]."}
        elif isinstance(item, serializers.CharField):
            spec = {"type": ["string", "null"]}
        else:
            raise TypeError(f"Unsupported argument type for {tool.name}.{name}.")
        if item.help_text:
            spec["description"] = str(item.help_text)
        properties[name] = spec
    return {
        "name": tool.name, "description": tool.description,
        "parameters": {"type": "object", "properties": properties,
                       "required": list(properties), "additionalProperties": False},
    }
