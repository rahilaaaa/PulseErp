"""Explicit presentation metadata for the permission catalog.

This never decides authorization. Codenames remain the sole security contract.
Keep scope rules here so clients do not guess from the final codename segment.
"""

from django.utils.text import capfirst


SCOPED_SUFFIXES = {
    "view_own": ("view", "own", "View · Own"),
    "view_team": ("view", "team", "View · Team"),
    "view_project": ("view", "project", "View · Project"),
    "view_all": ("view", "company", "View · Company"),
    "manage_assigned": ("manage", "assigned", "Manage · Assigned"),
    "manage_all": ("manage", "company", "Manage · Company"),
}

LEGACY_SCOPES = {
    "hrms.employee.view": "Legacy: own and direct reports",
    "hrms.attendance.view": "Legacy: own and direct reports",
    "hrms.leave.view": "Legacy: own and direct reports",
}

RESOURCE_LABELS = {
    "company.settings": "Company settings",
    "company.logo": "Company logo",
    "roles.permissions": "Role permissions",
    "notifications.preferences": "Notification preferences",
}


def permission_presentation(permission):
    parts = permission.codename.split(".")
    namespace = parts[0]
    path = parts[1:]
    if namespace in {"hrms", "project_management"}:
        resource_parts = path[:-1]
    else:
        resource_parts = parts[:-1]

    raw_action = parts[-1]
    scope = "none"
    if raw_action in SCOPED_SUFFIXES:
        action, scope, action_label = SCOPED_SUFFIXES[raw_action]
    elif len(resource_parts) > 1 and resource_parts[-1] in {"own", "team", "all"}:
        segment = resource_parts.pop()
        scope = "company" if segment == "all" else segment
        action = raw_action
        action_label = f"{capfirst(action.replace('_', ' '))} · {scope.title()}"
    else:
        action = raw_action
        action_label = capfirst(action.replace("_", " "))

    if permission.codename in LEGACY_SCOPES:
        scope = "legacy"
        action_label = f"{action_label} · Legacy"

    resource_key = ".".join(([namespace] if namespace in {"hrms", "project_management"} else []) + resource_parts)
    if not resource_key:
        resource_key = namespace
    resource_label = RESOURCE_LABELS.get(resource_key)
    if resource_label is None:
        display_parts = resource_parts or [namespace]
        resource_label = " ".join(capfirst(part.replace("_", " ")) for part in display_parts)

    return {
        "resource_key": resource_key,
        "resource_label": resource_label,
        "action_key": action,
        "action_label": action_label,
        "scope": scope,
        "scope_note": LEGACY_SCOPES.get(permission.codename, ""),
    }
