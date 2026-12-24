from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.authorization.services.provisioning import (
    provision_company_system_roles,
)
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership
from apps.notifications import core_events


class UserAlreadyHasCompany(Exception):
    pass


def create_company_for_user(*, user, validated_data):
    User = get_user_model()

    with transaction.atomic():
        # Prevent concurrent initial company creation for this user.
        user = (
            User.objects
            .select_for_update()
            .get(pk=user.pk)
        )

        if not CompanyMembership.objects.filter(user=user).exists():
            company = Company.objects.create(
                **validated_data,
                business_email=user.email.strip().lower(),
                status=Company.Status.ACTIVE,
                onboarding_completed=False,
            )

            membership = CompanyMembership.objects.create(
                user=user,
                company=company,
                role=CompanyMembership.Role.OWNER,
                status=CompanyMembership.Status.ACTIVE,
                joined_at=timezone.now(),
            )

            # Provision Company Admin and other system roles.
            # This remains inside the company creation transaction.
            provision_company_system_roles(company=company)
            return company, membership

    # The conflict exits the transaction normally before reaching the controller.
    raise UserAlreadyHasCompany


@transaction.atomic
def complete_company_onboarding(company, user):
    company = Company.objects.select_for_update().get(
        pk=company.pk
    )

    if company.status != Company.Status.ACTIVE:
        raise ValidationError("This company is not active.")

    membership = CompanyMembership.objects.filter(
        company=company,
        user=user,
        status=CompanyMembership.Status.ACTIVE,
    ).first()

    if membership is None:
        raise PermissionDenied(
            "You do not have an active membership in this company."
        )

    allowed_roles = {
        CompanyMembership.Role.OWNER,
        CompanyMembership.Role.ADMIN,
    }

    if membership.role not in allowed_roles:
        raise PermissionDenied(
            "Only company owners and admins can complete onboarding."
        )

    if company.onboarding_completed:
        return company

    company.onboarding_completed = True
    company.save(
        update_fields=["onboarding_completed", "updated_at"]
    )
    core_events.company_registered(company, actor=user)

    return company