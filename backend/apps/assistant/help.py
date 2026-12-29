"""Core help articles, page names and the keyword matching used for guidance."""
import re

from rest_framework import serializers

from .answers import answer, notice, steps_card
from .registry import Article, Tool, catalog

PAGES = {
    "overview": "Overview", "modules": "Modules", "roles": "Roles & Permissions", "users": "Users",
    "company-details": "Company Details", "billing": "Billing", "my-profile": "My Profile",
}

HELP = (
    Article(
        id="invite-user", title="Invite a user", page="users",
        keywords=("invite", "invitation", "add user", "add member", "new user", "add teammate", "add colleague"),
        all_of=("users.view", "users.invite", "roles.view", "roles.assign"), any_of=(),
        steps=("Open Users.", "Select “+ Invite member”.", "Enter the person’s name and email address.",
               "Under “Assign roles”, choose at least one role.", "Select “Send invitation”."),
        labels={"features/members/pages/UsersPage.tsx": ("+ Invite member", "Assign roles", "Send invitation")},
    ),
    Article(
        id="create-role", title="Create a role and set its permissions", page="roles",
        keywords=("role", "create role", "permission", "change permission", "give access", "grant access"),
        all_of=("roles.view",), any_of=("roles.create", "roles.update", "roles.manage"),
        steps=("Open Roles & Permissions.", "Select “+ Create role” and enter the “Role name”.",
               "Choose the permissions this role should have.", "Select “Save permissions”.",
               "Assign the role to people from the Users page."),
        labels={"features/authorization/pages/RolesPage.tsx": ("+ Create role", "Role name", "Save permissions")},
    ),
    Article(
        id="company-settings", title="Update company settings", page="company-details",
        keywords=("company settings", "company details", "company timezone", "company profile", "company address",
                  "company logo", "company name"),
        all_of=("company.settings.view", "company.settings.update"), any_of=(),
        steps=("Open Company Details.", "Change the details you need. “Company timezone” sets what counts as today.",
               "Select “Save changes”."),
        labels={"features/companies/pages/CompanyDetailsPage.tsx": ("Company timezone", "Save changes")},
    ),
    Article(
        id="install-module", title="Install a module", page="modules",
        keywords=("install", "install module", "enable module", "add module", "new module"),
        all_of=("modules.view", "modules.install"), any_of=(),
        steps=("Open Modules.", "Find the module you need.",
               "Select “Install module” and follow the steps shown. Some modules need a subscription."),
        labels={"features/modules/pages/ModulesPage.tsx": ("Install module",)},
    ),
)


def _words(text):
    """Lower-case words without simple endings, so “approving leaves” matches “approve leave”."""
    return {re.sub(r"(?:ing|ed|es|s|e)$", "", word) if len(word) > 3 else word
            for word in re.findall(r"[a-z]+", text.lower())}


def articles(ctx):
    """Articles whose module is available to this company."""
    return [item for item in catalog().articles if not item.module or item.module in ctx.modules]


def may_use(ctx, article):
    return ctx.permissions.issuperset(article.all_of) and (not article.any_of or ctx.has(*article.any_of))


def find_article(ctx, text):
    words = _words(text)
    best, best_score = None, 0
    for item in articles(ctx):
        score = max((len(_words(key)) for key in item.keywords if _words(key) <= words), default=0)
        if score > best_score:
            best, best_score = item, score
    return best


def pages(ctx):
    return {key: label for key, (label, module) in catalog().pages.items() if not module or module in ctx.modules}


def find_page(ctx, name):
    wanted = _words(re.sub(r"\b(?:the|page|screen|please|my own)\b", " ", name.lower()))
    return next((key for key, label in pages(ctx).items() if wanted and _words(label) == wanted), None)


def show_article(ctx, article):
    if not may_use(ctx, article):
        return answer("Your current access doesn’t include this. Ask a workspace administrator for help.",
                      cards=[notice(article.title)])
    return answer(f"Here is how to {article.title[0].lower()}{article.title[1:]}.",
                  cards=[steps_card(article.title, article.steps, article.page)])


def _help(ctx, args):
    return show_article(ctx, next(item for item in articles(ctx) if item.id == args["article"]))


def _open_page(ctx, args):
    label = pages(ctx)[args["page"]]
    return answer(f"Here is the link to {label}.", cards=[steps_card(label, page=args["page"])])


def _choice(name, options):
    return type("Args", (serializers.Serializer,), {name: serializers.ChoiceField(list(options))})


def tools(ctx):
    """Core tools, limited to the articles and pages this caller's modules provide."""
    titles = "; ".join(f"{item.id}: {item.title}" for item in articles(ctx))
    return (
        Tool("core.help", f"Explain how to do something in the application, step by step. Articles: {titles}.",
             _choice("article", [item.id for item in articles(ctx)]), (), _help),
        Tool("core.open_page", "Give a link to a page when the person asks to open or go to it.",
             _choice("page", pages(ctx)), (), _open_page),
    )
