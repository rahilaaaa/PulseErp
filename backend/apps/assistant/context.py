"""Who is asking, and the signed tokens that carry a conversation."""
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core import signing
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from apps.accounts.models import User
from apps.authorization.access import get_company_permissions
from apps.companies.models import Company
from apps.company_modules.services.availability import module_available_for_company
from apps.memberships.models import CompanyMembership
from apps.memberships.permissions.company_access import HasActiveCompany

TOKEN_SECONDS = 900


class ContextExpired(APIException):
    status_code = 409
    default_detail = {"code": "context_expired", "detail": "This conversation has expired. Start a new one."}
    default_code = "context_expired"


@dataclass(frozen=True)
class Ctx:
    user: User
    company: Company
    membership: CompanyMembership
    permissions: frozenset
    modules: frozenset
    now: datetime               # current time in the company timezone

    @property
    def today(self) -> date:
        return self.now.date()

    def has(self, *codenames):
        return bool(self.permissions.intersection(codenames))

    @property
    def owner(self):
        return [self.user.pk, self.company.pk, self.membership.pk]


def build_ctx(request):
    """Read the caller's access afresh. Nothing here comes from the question or the model."""
    if not HasActiveCompany().has_permission(request, None):
        raise PermissionDenied()
    membership = request.company_membership
    if request.auth.get("membership_id") != membership.pk:
        raise PermissionDenied()
    company = request.company
    try:
        now = timezone.localtime(timezone.now(), ZoneInfo(company.timezone))
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValidationError({"company": "The company timezone is invalid."}) from exc
    return Ctx(
        user=request.user, company=company, membership=membership,
        permissions=frozenset(get_company_permissions(user=request.user, company=company)),
        modules=frozenset(
            manifest.key for manifest in settings.PULSE_PLUGIN_REGISTRY.get_all_plugins()
            if manifest.assistant_module and module_available_for_company(company, manifest.key)
        ),
        now=now,
    )


def sign(ctx, kind, data):
    return signing.dumps([ctx.owner, data], salt="assistant." + kind)


def read(ctx, kind, token):
    """Data signed for this user, company and membership. Being signed never replaces an access check."""
    try:
        owner, data = signing.loads(token, salt="assistant." + kind, max_age=TOKEN_SECONDS)
    except (signing.BadSignature, TypeError, ValueError, AttributeError) as exc:
        raise ContextExpired() from exc
    if owner != ctx.owner:
        raise ContextExpired()
    return data
