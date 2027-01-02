import hashlib
import json
import uuid

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.authorization.access import get_company_permissions
from apps.authorization.models import CompanyRole, RolePermission
from apps.authorization.services.delegation import lock_actor_authority
from apps.invitations.integrations import send_invitation_email
from apps.invitations.serializers import CreateInvitationSerializer
from apps.invitations.services.management import create_invitation
from .models import AIAuditLog, AIToolExecution
from . import limits
from .context import build_ctx, read, sign
from .views import AssistantView

REQUIRED = {"users.view", "users.invite", "roles.assign", "roles.view"}


def choices(request, selected=None):
    held = get_company_permissions(user=request.user, company=request.company)
    if not REQUIRED.issubset(held):
        raise PermissionDenied()
    roles = CompanyRole.objects.filter(company=request.company, is_system=False, is_protected=False)
    if selected is not None:
        roles = roles.select_for_update().filter(pk=selected)
    roles = list(roles.order_by("name", "pk"))
    grants = {role.pk: set() for role in roles}
    for pk, code in RolePermission.objects.filter(role__in=roles, permission__is_active=True).values_list(
            "role_id", "permission__codename"):
        grants[pk].add(code)
    return [{"id": role.pk, "name": role.name, "codes": sorted(grants[role.pk])}
            for role in roles if grants[role.pk] <= held]


def fields(request, email, role_id):
    serializer = CreateInvitationSerializer(data={"email": email, "role_ids": [role_id]},
                                            context={"request": request})
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def preview(request, email, role):
    details = {"email": email, "role": role, "company": request.company.name}
    return hashlib.sha256(json.dumps(details, sort_keys=True).encode()).hexdigest()


def open_ctx(request):
    """The caller, only when actions are switched on. Otherwise these endpoints do not exist."""
    if not limits.writes_enabled():
        raise NotFound()
    ctx = build_ctx(request)
    if not limits.enabled(ctx):
        raise PermissionDenied()
    return ctx


class PrepareInvitation(AssistantView):
    def post(self, request):
        ctx = open_ctx(request)
        roles = choices(request)
        if "roleId" not in request.data:
            return Response({"roles": [{"id": role["id"], "name": role["name"]} for role in roles]})
        data = fields(request, request.data.get("email"), request.data["roleId"])
        role = next((item for item in roles if item["id"] == data["role_ids"][0]), None)
        if not role:
            raise PermissionDenied()
        email = data["email"]
        proposal = {"nonce": str(uuid.uuid4()), "digest": preview(request, email, role)}
        return Response({"email": email, "role": role["name"], "company": request.company.name,
                         "challenge": sign(ctx, "invite", proposal)})


class ConfirmInvitation(AssistantView):
    def post(self, request):
        proposal = read(open_ctx(request), "invite", request.data.get("challenge"))
        with transaction.atomic():
            try:
                lock_actor_authority(actor_user=request.user, company=request.company)
            except DjangoValidationError as exc:
                raise PermissionDenied() from exc
            open_ctx(request)
            role_id = request.data.get("roleId")
            if type(role_id) is not int or role_id <= 0:
                raise ValidationError("Select a role.")
            roles = choices(request, role_id)
            data = fields(request, request.data.get("email"), role_id)
            if not roles or preview(request, data["email"], roles[0]) != proposal["digest"]:
                raise ValidationError("Invitation details changed. Review the invitation again.")
            execution, created = AIToolExecution.objects.get_or_create(
                request_id=proposal["nonce"], defaults={"company_id": request.company.pk,
                "user_id": request.user.pk, "membership_id": request.company_membership.pk, "tool": "core.invite", "outcome": "created"})
            if not created:
                return Response({"message": "Invitation already created. Check Users → Invitations."})
            invitation, token = create_invitation(company=request.company, invited_by=request.user, **data)
            audit = AIAuditLog.objects.create(company_id=request.company.pk, user_id=request.user.pk,
                                              execution=execution, membership_id=request.company_membership.pk,
                                              tool="core.invite", outcome="created")
            result = {"message": "Invitation created. Email delivery is unconfirmed."}

            def dispatch():
                try:
                    send_invitation_email(invitation, token)
                except Exception:
                    result["message"] = "Invitation created, but the email attempt failed. Check Users → Invitations."
                    AIAuditLog.objects.filter(pk=audit.pk).update(outcome="email_attempt_failed")

            transaction.on_commit(dispatch)
        return Response({**result, "id": invitation.pk}, status=201)
