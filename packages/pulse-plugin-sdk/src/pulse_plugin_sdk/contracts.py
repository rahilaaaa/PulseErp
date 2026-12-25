
from dataclasses import dataclass
from typing import Protocol, runtime_checkable
import re


PLUGIN_API_VERSION = "1.0"


@dataclass(frozen=True, slots=True)
class PluginPermission:
    """
    Permission definition declared by a Pulse plugin.

    The plugin key determines the permission namespace.
    """

    codename: str
    name: str
    description: str = ""
    is_active: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.codename, str) or not re.fullmatch(
            r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+",
            self.codename,
        ):
            raise ValueError(
                "Permission codename must use dot-separated "
                "lowercase identifiers."
            )

        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Permission name cannot be empty.")

        if not isinstance(self.description, str):
            raise TypeError("Permission description must be a string.")

        if not isinstance(self.is_active, bool):
            raise TypeError("Permission is_active must be a boolean.")


@dataclass(frozen=True, slots=True)
class PluginNotificationEvent:
    """Notification defaults and preference visibility for one plugin event."""

    event_type: str
    label: str
    description: str
    permission: str | None = None
    email: bool = False
    mandatory: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.event_type, str) or len(self.event_type) > 60 or not re.fullmatch(
            r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+", self.event_type
        ):
            raise ValueError("Invalid notification event type.")
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("Notification label cannot be empty.")
        if not isinstance(self.description, str):
            raise TypeError("Notification description must be a string.")
        if not isinstance(self.email, bool) or not isinstance(self.mandatory, bool):
            raise TypeError("Notification defaults must be boolean.")


@dataclass(frozen=True, slots=True)
class PluginManifest:
    """
    Metadata describing a Pulse plugin.

    Every plugin must expose one valid manifest.
    """

    key: str
    name: str
    version: str
    description: str
    api_version: str

    # Django integration metadata
    django_app_config: str
    url_prefix: str
    url_module: str

    # Optional plugin permissions
    permissions: tuple[PluginPermission, ...] = ()
    notification_events: tuple[PluginNotificationEvent, ...] = ()

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", self.key):
            raise ValueError(
                "Plugin key must contain lowercase letters, "
                "numbers and underscores, and start with a letter."
            )

        if not self.name.strip():
            raise ValueError("Plugin name cannot be empty.")

        if not self.version.strip():
            raise ValueError("Plugin version cannot be empty.")

        if not self.description.strip():
            raise ValueError("Plugin description cannot be empty.")

        if not self.api_version.strip():
            raise ValueError("Plugin API version cannot be empty.")

        if not self.django_app_config.strip():
            raise ValueError("Django app config cannot be empty.")

        if not re.fullmatch(r"[a-z][a-z0-9_-]*", self.url_prefix):
            raise ValueError(
                "URL prefix must start with a lowercase letter "
                "and contain only lowercase letters, numbers, "
                "underscores, and hyphens."
            )

        if not self.url_module.strip():
            raise ValueError("URL module cannot be empty.")

        if not isinstance(self.permissions, tuple):
            raise TypeError("Permissions must be provided as a tuple.")

        codenames = []

        for permission in self.permissions:
            if not isinstance(permission, PluginPermission):
                raise TypeError(
                    "Every permission must be a PluginPermission instance."
                )

            # A plugin can only declare permissions in its own namespace.
            if not permission.codename.startswith(f"{self.key}."):
                raise ValueError(
                    f"Plugin '{self.key}' cannot declare permission "
                    f"'{permission.codename}'. Permission codenames "
                    "must start with the plugin key."
                )

            codenames.append(permission.codename)

        if len(codenames) != len(set(codenames)):
            raise ValueError(
                f"Plugin '{self.key}' declares duplicate permission codenames."
            )

        if not isinstance(self.notification_events, tuple):
            raise TypeError("Notification events must be provided as a tuple.")
        if self.notification_events and len(self.key) > 40:
            raise ValueError("Notification module keys cannot exceed 40 characters.")
        event_types = set()
        for event in self.notification_events:
            if not isinstance(event, PluginNotificationEvent):
                raise TypeError("Every notification must be a PluginNotificationEvent.")
            if not event.event_type.startswith(f"{self.key}."):
                raise ValueError(f"Notification '{event.event_type}' must belong to '{self.key}'.")
            if event.event_type in event_types:
                raise ValueError(f"Duplicate notification event '{event.event_type}'.")
            if event.permission is not None and event.permission not in codenames:
                raise ValueError(f"Undeclared notification permission '{event.permission}'.")
            event_types.add(event.event_type)


@runtime_checkable
class PulsePlugin(Protocol):
    """
    Interface every Pulse plugin must implement.
    """

    manifest: PluginManifest

    def register(self, registry: "PluginRegistryProtocol") -> None:
        ...


@runtime_checkable
class PluginRegistryProtocol(Protocol):
    """
    Minimal interface exposed to plugin registration code.
    """

    def register_plugin(self, manifest: PluginManifest) -> None:
        ...
