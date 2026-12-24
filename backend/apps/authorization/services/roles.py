from apps.authorization.reserved import is_reserved_role_slug
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.utils.text import slugify

from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.authorization.services.delegation import assert_actor_can_grant
from apps.invitations.models import InvitationRole
from apps.memberships.models import MembershipRole


@transaction.atomic
def trusted_assign_permissions_to_role(*, role, permission_ids):
    """
    TRUSTED INTERNAL OPERATION. No actor is checked, so this must never be called from a
    request handler or any user-initiated path. Request handlers use replace_role_permissions
    with an explicit actor.

    Assign active permissions to a company-specific role.

    Protected roles cannot be modified through ordinary services.
    """
    locked_role = (
        CompanyRole.objects
        .select_for_update()
        .get(pk=role.pk)
    )

    if locked_role.is_protected:
        raise ValidationError(
            "Permissions cannot be modified for protected roles."
        )

    permission_ids = list(permission_ids)

    if any(
        isinstance(permission_id, bool)
        or not isinstance(permission_id, int)
        or permission_id <= 0
        for permission_id in permission_ids
    ):
        raise ValidationError(
            "Permission IDs must be valid positive integers."
        )

    if len(permission_ids) != len(set(permission_ids)):
        raise ValidationError("Duplicate permission IDs are not allowed.")

    if not permission_ids:
        return []

    permissions = list(
        Permission.objects
        .select_for_update()
        .filter(pk__in=permission_ids)
    )

    if len(permissions) != len(permission_ids):
        raise ValidationError(
            "One or more selected permissions do not exist."
        )

    inactive_permissions = [
        permission.codename
        for permission in permissions
        if not permission.is_active
    ]

    if inactive_permissions:
        raise ValidationError(
            "Inactive permissions cannot be assigned: "
            + ", ".join(sorted(inactive_permissions))
        )

    assigned = []

    for permission in permissions:
        role_permission, created = RolePermission.objects.get_or_create(
            role=locked_role,
            permission=permission,
        )

        if created:
            assigned.append(role_permission)

    return assigned


@transaction.atomic
def trusted_remove_permissions_from_role(*, role, permission_ids):
    """
    TRUSTED INTERNAL OPERATION. No actor is checked; never call from a request handler.

    Remove permissions from a company-specific role.

    Protected roles cannot be modified through ordinary services.
    """
    locked_role = (
        CompanyRole.objects
        .select_for_update()
        .get(pk=role.pk)
    )

    if locked_role.is_protected:
        raise ValidationError(
            "Permissions cannot be modified for protected roles."
        )

    permission_ids = list(permission_ids)

    if any(
        isinstance(permission_id, bool)
        or not isinstance(permission_id, int)
        or permission_id <= 0
        for permission_id in permission_ids
    ):
        raise ValidationError(
            "Permission IDs must be valid positive integers."
        )

    if len(permission_ids) != len(set(permission_ids)):
        raise ValidationError("Duplicate permission IDs are not allowed.")

    if not permission_ids:
        return 0

    deleted_count, _ = RolePermission.objects.filter(
        role=locked_role,
        permission_id__in=permission_ids,
    ).delete()

    return deleted_count


@transaction.atomic
def update_company_role(*, role, name=None, description=None):
    """
    Update a company role.

    Protected roles cannot be modified.
    Non-protected system roles may be updated.
    """
    locked_role = (
        CompanyRole.objects
        .select_for_update()
        .get(pk=role.pk)
    )

    if locked_role.is_protected:
        raise ValidationError(
            "Protected roles cannot be modified."
        )

    update_fields = []

    if name is not None:
        if not isinstance(name, str):
            raise ValidationError("Role name must be a string.")

        name = name.strip()

        if not name:
            raise ValidationError("Role name cannot be empty.")

        if len(name) > 100:
            raise ValidationError(
                "Role name cannot exceed 100 characters."
            )

        new_slug = slugify(name)

        if not new_slug:
            raise ValidationError(
                "Role name must contain valid characters."
            )

        if is_reserved_role_slug(new_slug) and new_slug != locked_role.slug:
            raise ValidationError(
                "This role name is reserved."
            )

        duplicate = CompanyRole.objects.filter(
            company_id=locked_role.company_id,
            slug=new_slug,
        ).exclude(
            pk=locked_role.pk,
        ).exists()

        if duplicate:
            raise ValidationError(
                "A role with this name already exists."
            )

        locked_role.name = name
        locked_role.slug = new_slug
        update_fields.extend(["name", "slug"])

    if description is not None:
        if not isinstance(description, str):
            raise ValidationError(
                "Role description must be a string."
            )

        locked_role.description = description
        update_fields.append("description")

    if update_fields:
        update_fields.append("updated_at")
        locked_role.save(update_fields=update_fields)

    return locked_role


@transaction.atomic
def replace_role_permissions(*, role, permission_ids, actor_user):
    """
    Replace all permissions assigned to a non-protected role.

    Only active permissions can be assigned.
    An empty permission list removes editable active permissions. Existing
    inactive grants are retained because they are absent from the catalog.

    actor_user is required. Every permission newly added to the role must be effectively
    held by that actor. Removals are not restricted. A missing actor fails closed.
    """
    locked_role = (
        CompanyRole.objects
        .select_for_update()
        .get(pk=role.pk)
    )

    if locked_role.is_protected:
        raise ValidationError(
            "Permissions cannot be modified for protected roles."
        )

    if permission_ids is None:
        raise ValidationError(
            "Permission IDs must be provided."
        )

    permission_ids = list(permission_ids)

    if any(
        isinstance(permission_id, bool)
        or not isinstance(permission_id, int)
        or permission_id <= 0
        for permission_id in permission_ids
    ):
        raise ValidationError(
            "Permission IDs must be valid positive integers."
        )

    if len(permission_ids) != len(set(permission_ids)):
        raise ValidationError(
            "Duplicate permission IDs are not allowed."
        )

    permissions = list(
        Permission.objects
        .select_for_update()
        .filter(pk__in=permission_ids)
    )

    if len(permissions) != len(permission_ids):
        raise ValidationError(
            "One or more selected permissions do not exist."
        )

    inactive_permissions = [
        permission.codename
        for permission in permissions
        if not permission.is_active
    ]

    if inactive_permissions:
        raise ValidationError(
            "Inactive permissions cannot be assigned: "
            + ", ".join(sorted(inactive_permissions))
        )

    existing_ids = set(
        RolePermission.objects.filter(
            role=locked_role,
        ).values_list(
            "permission_id",
            flat=True,
        )
    )

    assert_actor_can_grant(
        actor_user=actor_user,
        company=locked_role.company,
        codenames=[
            permission.codename
            for permission in permissions
            if permission.pk not in existing_ids
        ],
    )

    # Inactive grants are absent from the editable catalog. Keep them when an
    # administrator saves visible permissions; they cannot be selected here.
    RolePermission.objects.filter(
        role=locked_role,
        permission__is_active=True,
    ).exclude(
        permission_id__in=permission_ids,
    ).delete()

    # Add newly selected permissions.

    new_permissions = [
        RolePermission(
            role=locked_role,
            permission=permission,
        )
        for permission in permissions
        if permission.pk not in existing_ids
    ]

    RolePermission.objects.bulk_create(new_permissions)

    return list(
        RolePermission.objects
        .filter(role=locked_role)
        .select_related("permission")
        .order_by("permission__module_key", "permission__codename")
    )


@transaction.atomic
def delete_company_role(*, role):
    """
    Delete an unused custom role.

    Protected and system roles cannot be deleted.
    Roles assigned to memberships or invitations cannot be deleted.
    """
    locked_role = (
        CompanyRole.objects
        .select_for_update()
        .get(pk=role.pk)
    )

    if locked_role.is_protected:
        raise ValidationError(
            "Protected roles cannot be deleted."
        )

    if locked_role.is_system:
        raise ValidationError(
            "System roles cannot be deleted."
        )

    if MembershipRole.objects.filter(
        role=locked_role,
    ).exists():
        raise ValidationError(
            "This role is assigned to company members. "
            "Reassign those members before deleting it."
        )

    if InvitationRole.objects.filter(
        role=locked_role,
    ).exists():
        raise ValidationError(
            "This role is assigned to pending invitations. "
            "Update those invitations before deleting it."
        )

    try:
        # Use a savepoint so a concurrent assignment protected
        # by the database does not leave the outer transaction broken.
        with transaction.atomic():
            locked_role.delete()
    except ProtectedError as exc:
        raise ValidationError(
            "This role is still referenced and cannot be deleted."
        ) from exc

    return True
