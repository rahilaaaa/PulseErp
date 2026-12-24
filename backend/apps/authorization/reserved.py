"""Role slugs that users cannot create or take by rename.

Slugs of system roles and of migration-owned roles are reserved. A user-created role can then
never share a slug with a role that the platform or a migration owns, so a slug match identifies
the owner of a role.

The legacy billing slug is repeated here rather than imported from the migration module,
because migrations must not depend on application code that may change.
"""

from apps.authorization.services.provisioning import SYSTEM_ROLE_DEFINITIONS

LEGACY_BILLING_ROLE_SLUG = "legacy-billing-administrators"

RESERVED_ROLE_SLUGS = frozenset(
    {definition["slug"] for definition in SYSTEM_ROLE_DEFINITIONS.values()}
    | {LEGACY_BILLING_ROLE_SLUG}
)


def is_reserved_role_slug(slug):
    return slug in RESERVED_ROLE_SLUGS
