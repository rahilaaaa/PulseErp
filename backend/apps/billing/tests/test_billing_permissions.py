from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole

SUBSCRIPTIONS = "/api/billing/subscriptions/"
CREATE_ORDER = "/api/billing/payments/create-order/"
VERIFY = "/api/billing/payments/verify/"

VIEW_DENIED = "You do not have permission to view billing."
MANAGE_DENIED = "You do not have permission to manage billing."
CREATE_DENIED = "You do not have permission to create subscriptions."


def make_company(name):
    return Company.objects.create(name=name, business_email=f"{name.lower().replace(' ', '')}@example.com", status=Company.Status.ACTIVE)


def make_user(email):
    return User.objects.create_user(email=email, password="TestPassword123!")


def make_membership(user, company, role=CompanyMembership.Role.MEMBER, status=CompanyMembership.Status.ACTIVE):
    return CompanyMembership.objects.create(user=user, company=company, role=role, status=status)


def make_role(company, name, codenames=(), *, is_system=False, is_protected=False):
    role = CompanyRole.objects.create(
        company=company,
        name=name,
        slug=name.lower().replace(" ", "-"),
        is_system=is_system,
        is_protected=is_protected,
    )
    for codename in codenames:
        RolePermission.objects.create(role=role, permission=Permission.objects.get(codename=codename))
    return role


def assign(membership, role):
    MembershipRole.objects.create(membership=membership, role=role)


def client_for(user, company):
    client = APIClient()
    client.force_authenticate(user=user, token={"company_id": company.pk})
    return client


class BillingPermissionTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_core_permissions", verbosity=0)

        cls.company = make_company("Billing Alpha")
        cls.other_company = make_company("Billing Beta")

        cls.owner = make_user("owner@billing.test")
        make_membership(cls.owner, cls.company, CompanyMembership.Role.OWNER)

        cls.member = make_user("member@billing.test")
        make_membership(cls.member, cls.company)

        cls.legacy_admin = make_user("admin@billing.test")
        make_membership(cls.legacy_admin, cls.company, CompanyMembership.Role.ADMIN)

        cls.suspended_owner = make_user("suspended@billing.test")
        make_membership(cls.suspended_owner, cls.company, CompanyMembership.Role.OWNER, CompanyMembership.Status.SUSPENDED)

        view_role = make_role(cls.company, "Billing Viewers", ["billing.view"])
        manage_role = make_role(cls.company, "Billing Managers", ["billing.manage"])
        cls.manage_role = manage_role
        create_role = make_role(cls.company, "Billing Creators", ["billing.create"])
        full_role = make_role(cls.company, "Billing Full", ["billing.view", "billing.create", "billing.manage"])
        none_role = make_role(cls.company, "Operations", ["dashboard.view"])

        cls.viewer = make_user("viewer@billing.test")
        assign(make_membership(cls.viewer, cls.company), view_role)

        cls.manager = make_user("manager@billing.test")
        cls.manager_membership = make_membership(cls.manager, cls.company)
        assign(cls.manager_membership, manage_role)

        cls.creator = make_user("creator@billing.test")
        assign(make_membership(cls.creator, cls.company), create_role)

        cls.full = make_user("full@billing.test")
        assign(make_membership(cls.full, cls.company), full_role)

        cls.no_billing = make_user("operations@billing.test")
        assign(make_membership(cls.no_billing, cls.company), none_role)

        # Holds every billing permission, but only in the other company.
        cls.cross_company_user = make_user("cross@billing.test")
        make_membership(cls.cross_company_user, cls.company)
        other_membership = make_membership(cls.cross_company_user, cls.other_company)
        assign(other_membership, make_role(cls.other_company, "Other Managers", ["billing.view", "billing.create", "billing.manage"]))


class BillingReadWriteAuthorizationTests(BillingPermissionTestCase):
    def test_owner_reads_and_mutates(self):
        client = client_for(self.owner, self.company)
        self.assertEqual(client.get(SUBSCRIPTIONS).status_code, 200)
        self.assertEqual(client.post(SUBSCRIPTIONS, {}, format="json").status_code, 400)

    def test_view_only_reads_but_cannot_mutate(self):
        client = client_for(self.viewer, self.company)
        self.assertEqual(client.get(SUBSCRIPTIONS).status_code, 200)

        response = client.post(SUBSCRIPTIONS, {}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], CREATE_DENIED)

        self.assertEqual(client.post(CREATE_ORDER, {}, format="json").status_code, 403)
        self.assertEqual(client.post(VERIFY, {}, format="json").status_code, 403)
        self.assertEqual(client.post(f"{SUBSCRIPTIONS}1/cancel/", {}, format="json").status_code, 403)
        self.assertEqual(client.post(f"{SUBSCRIPTIONS}1/renew/", {}, format="json").status_code, 403)

    def test_manage_only_mutates_without_billing_history(self):
        client = client_for(self.manager, self.company)

        history = client.get(SUBSCRIPTIONS)
        self.assertEqual(history.status_code, 403)
        self.assertEqual(history.json()["detail"], VIEW_DENIED)

        # Starting a subscription needs billing.create.
        response = client.post(SUBSCRIPTIONS, {}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], CREATE_DENIED)

        # Authorized mutations reach validation (400) or lookup (404), never 403.
        self.assertEqual(client.post(CREATE_ORDER, {}, format="json").status_code, 400)
        self.assertEqual(client.post(VERIFY, {}, format="json").status_code, 400)
        self.assertEqual(client.post(f"{SUBSCRIPTIONS}999999/cancel/", {}, format="json").status_code, 404)

    def test_create_only_starts_subscriptions_but_cannot_view_or_manage(self):
        client = client_for(self.creator, self.company)
        self.assertEqual(client.post(SUBSCRIPTIONS, {}, format="json").status_code, 400)

        self.assertEqual(client.get(SUBSCRIPTIONS).status_code, 403)
        for url in (CREATE_ORDER, VERIFY, f"{SUBSCRIPTIONS}1/cancel/", f"{SUBSCRIPTIONS}1/renew/"):
            response = client.post(url, {}, format="json")
            self.assertEqual(response.status_code, 403, url)
            self.assertEqual(response.json()["detail"], MANAGE_DENIED, url)

    def test_holder_of_all_permissions_reads_and_mutates(self):
        client = client_for(self.full, self.company)
        self.assertEqual(client.get(SUBSCRIPTIONS).status_code, 200)
        self.assertEqual(client.post(SUBSCRIPTIONS, {}, format="json").status_code, 400)
        self.assertEqual(client.post(CREATE_ORDER, {}, format="json").status_code, 400)

    def test_ordinary_member_is_denied_reads_and_writes(self):
        client = client_for(self.member, self.company)
        self.assertEqual(client.get(SUBSCRIPTIONS).status_code, 403)
        self.assertEqual(client.post(SUBSCRIPTIONS, {}, format="json").status_code, 403)

    def test_role_without_billing_permissions_is_denied(self):
        client = client_for(self.no_billing, self.company)
        self.assertEqual(client.get(SUBSCRIPTIONS).status_code, 403)
        self.assertEqual(client.post(CREATE_ORDER, {}, format="json").status_code, 403)

    def test_legacy_admin_membership_without_billing_role_is_denied(self):
        # The role name 'admin' no longer grants billing access at runtime.
        client = client_for(self.legacy_admin, self.company)
        self.assertEqual(client.get(SUBSCRIPTIONS).status_code, 403)
        self.assertEqual(client.post(SUBSCRIPTIONS, {}, format="json").status_code, 403)

    def test_suspended_owner_is_denied(self):
        client = client_for(self.suspended_owner, self.company)
        self.assertEqual(client.get(SUBSCRIPTIONS).status_code, 403)

    def test_billing_role_in_another_company_does_not_apply(self):
        client = client_for(self.cross_company_user, self.company)
        self.assertEqual(client.get(SUBSCRIPTIONS).status_code, 403)
        self.assertEqual(client.post(SUBSCRIPTIONS, {}, format="json").status_code, 403)

    def test_revoking_permission_takes_effect_on_next_request(self):
        client = client_for(self.manager, self.company)
        self.assertEqual(client.post(CREATE_ORDER, {}, format="json").status_code, 400)

        RolePermission.objects.filter(
            role=self.manage_role,
            permission__codename="billing.manage",
        ).delete()

        response = client.post(CREATE_ORDER, {}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], MANAGE_DENIED)


class BillingDeploymentGateTests(BillingPermissionTestCase):
    """Mirrors the deployment order: registration, protected grants, legacy transition, then the gate."""

    def setUp(self):
        super().setUp()
        from importlib import import_module

        from django.apps import apps as registry

        from apps.authorization.services.provisioning import provision_company_system_roles

        provision_company_system_roles(company=self.company)
        provision_company_system_roles(company=self.other_company)

        transition = import_module("apps.authorization.migrations.0007_legacy_admin_billing_transition")
        transition.grant_legacy_admin_billing(registry)

    def test_gate_passes_when_rows_grants_and_legacy_roles_are_in_place(self):
        call_command("verify_billing_authorization", verbosity=0)

    def test_gate_fails_when_a_company_admin_lacks_a_billing_grant(self):
        RolePermission.objects.filter(
            role__company=self.other_company,
            role__slug="company-admin",
            permission__codename="billing.view",
        ).delete()

        with self.assertRaises(CommandError):
            call_command("verify_billing_authorization", verbosity=0)

    def test_gate_fails_when_an_admin_membership_lacks_legacy_role(self):
        make_membership(make_user("unmigrated@billing.test"), self.other_company, CompanyMembership.Role.ADMIN)
        with self.assertRaises(CommandError):
            call_command("verify_billing_authorization", verbosity=0)
