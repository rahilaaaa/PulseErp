"""
Privilege-escalation regression tests for role and membership administration.

Each test asserts the secure outcome. A test that fails on the current code is a
confirmed escalation path. Synthetic accounts and a disposable test database only.
"""

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.authorization.access import has_company_permission
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.invitations.models import Invitation
from apps.memberships.models import CompanyMembership, MembershipRole

REFUSED = {400, 403, 404}


def make_company(name):
    return Company.objects.create(
        name=name,
        business_email=f"{name.lower().replace(' ', '')}@example.com",
        status=Company.Status.ACTIVE,
    )


def make_user(email):
    return User.objects.create_user(email=email, password="TestPassword123!")


def make_membership(user, company, role=CompanyMembership.Role.MEMBER):
    return CompanyMembership.objects.create(
        user=user, company=company, role=role, status=CompanyMembership.Status.ACTIVE,
    )


def make_role(company, slug, codenames=(), **extra):
    role = CompanyRole.objects.create(company=company, name=slug.replace("-", " ").title(), slug=slug, **extra)
    for codename in codenames:
        RolePermission.objects.create(role=role, permission=Permission.objects.get(codename=codename))
    return role


def assign(membership, role):
    MembershipRole.objects.create(membership=membership, role=role)


def client_for(user, company):
    client = APIClient()
    client.force_authenticate(user=user, token={"company_id": company.pk})
    return client


EDITOR_CODENAMES = (
    "roles.view",
    "roles.permissions.view",
    "roles.permissions.update",
    "roles.assign",
    "users.view",
)


class PrivilegeEscalationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_core_permissions", verbosity=0)

        cls.company = make_company("Escalation Co")
        cls.other_company = make_company("Escalation Other")

        cls.owner = make_user("owner@escalation.test")
        make_membership(cls.owner, cls.company, CompanyMembership.Role.OWNER)

        # Actor: can edit permissions and assign roles, but holds no billing or role-creation rights.
        cls.editor = make_user("editor@escalation.test")
        cls.editor_membership = make_membership(cls.editor, cls.company)
        cls.editor_role = make_role(cls.company, "editor", EDITOR_CODENAMES)
        assign(cls.editor_membership, cls.editor_role)

        # Non-protected custom role that holds billing.manage, which the editor does not hold.
        cls.helper_role = make_role(cls.company, "helper", ("billing.manage", "dashboard.view"))
        # Target that does not yet hold billing.manage, so the grant is a real addition.
        cls.grant_target_role = make_role(cls.company, "grant-target", ("dashboard.view",))

        cls.victim = make_user("victim@escalation.test")
        cls.victim_membership = make_membership(cls.victim, cls.company)

        cls.protected_role = make_role(cls.company, "company-admin", ("dashboard.view",), is_system=True, is_protected=True)

        cls.other_role = make_role(cls.other_company, "other-helper", ("dashboard.view",))
        cls.other_member = make_user("other-member@escalation.test")
        cls.other_membership = make_membership(cls.other_member, cls.other_company)

        cls.billing_manage = Permission.objects.get(codename="billing.manage")
        cls.editor_perm_ids = list(RolePermission.objects.filter(role=cls.editor_role).values_list("permission_id", flat=True))

        cls.editor_client = client_for(cls.editor, cls.company)

    def setUp(self):
        self.assertFalse(has_company_permission(user=self.editor, company=self.company, permission="billing.manage"))

    # --- Granting permissions the actor does not hold ---

    def test_cannot_add_unheld_permission_to_own_role(self):
        response = self.editor_client.put(
            f"/api/authorization/roles/{self.editor_role.pk}/permissions/",
            {"permission_ids": self.editor_perm_ids + [self.billing_manage.pk]},
            format="json",
        )
        self.assertIn(response.status_code, REFUSED, response.content)
        self.assertIn(b"cannot grant permissions you do not hold", response.content)
        self.assertFalse(has_company_permission(user=self.editor, company=self.company, permission="billing.manage"))

    def test_cannot_add_unheld_permission_to_other_custom_role(self):
        response = self.editor_client.put(
            f"/api/authorization/roles/{self.grant_target_role.pk}/permissions/",
            {"permission_ids": [Permission.objects.get(codename="dashboard.view").pk, self.billing_manage.pk]},
            format="json",
        )
        self.assertIn(response.status_code, REFUSED, response.content)
        self.assertFalse(RolePermission.objects.filter(role=self.grant_target_role, permission=self.billing_manage).exists())

    # --- Assigning roles the actor does not hold ---

    def test_cannot_assign_role_with_unheld_permissions_to_member(self):
        response = self.editor_client.patch(
            f"/api/memberships/members/{self.victim_membership.pk}/",
            {"role_ids": [self.helper_role.pk]},
            format="json",
        )
        self.assertIn(response.status_code, REFUSED, response.content)
        self.assertFalse(MembershipRole.objects.filter(membership=self.victim_membership, role=self.helper_role).exists())

    def test_cannot_assign_role_to_self(self):
        response = self.editor_client.patch(
            f"/api/memberships/members/{self.editor_membership.pk}/",
            {"role_ids": [self.editor_role.pk, self.helper_role.pk]},
            format="json",
        )
        self.assertIn(response.status_code, REFUSED, response.content)
        self.assertFalse(MembershipRole.objects.filter(membership=self.editor_membership, role=self.helper_role).exists())

    # --- Protected roles ---

    def test_cannot_modify_protected_role_permissions(self):
        response = self.editor_client.put(
            f"/api/authorization/roles/{self.protected_role.pk}/permissions/",
            {"permission_ids": [self.billing_manage.pk]},
            format="json",
        )
        self.assertIn(response.status_code, REFUSED, response.content)

    def test_cannot_assign_protected_role_to_member(self):
        response = self.editor_client.patch(
            f"/api/memberships/members/{self.victim_membership.pk}/",
            {"role_ids": [self.protected_role.pk]},
            format="json",
        )
        self.assertIn(response.status_code, REFUSED, response.content)

    # --- Role creation ---

    def test_actor_without_roles_create_cannot_create_role(self):
        response = self.editor_client.post("/api/authorization/roles/", {"name": "Escalated"}, format="json")
        self.assertIn(response.status_code, REFUSED, response.content)

    # --- Cross-company ---

    def test_cross_company_role_permission_edit_denied(self):
        response = self.editor_client.put(
            f"/api/authorization/roles/{self.other_role.pk}/permissions/",
            {"permission_ids": [self.billing_manage.pk]},
            format="json",
        )
        self.assertIn(response.status_code, REFUSED, response.content)

    def test_cross_company_membership_update_denied(self):
        response = self.editor_client.patch(
            f"/api/memberships/members/{self.other_membership.pk}/",
            {"role_ids": [self.helper_role.pk]},
            format="json",
        )
        self.assertIn(response.status_code, REFUSED, response.content)
        self.assertFalse(MembershipRole.objects.filter(membership=self.other_membership).exists())


class LegitimateDelegationTests(TestCase):
    """The delegation guard must not block administration the actor is entitled to perform."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_core_permissions", verbosity=0)

        cls.company = make_company("Delegation Co")

        cls.owner = make_user("owner@delegation.test")
        make_membership(cls.owner, cls.company, CompanyMembership.Role.OWNER)

        # Delegator holds billing.manage, so it may grant that permission onward.
        cls.delegator = make_user("delegator@delegation.test")
        cls.delegator_membership = make_membership(cls.delegator, cls.company)
        cls.delegator_role = make_role(cls.company, "delegator", EDITOR_CODENAMES + ("billing.manage",))
        assign(cls.delegator_membership, cls.delegator_role)

        cls.viewer_role = make_role(cls.company, "viewer", ("roles.view", "users.view"))
        cls.billing_helper = make_role(cls.company, "billing-helper", ("billing.manage",))

        cls.victim = make_user("victim@delegation.test")
        cls.victim_membership = make_membership(cls.victim, cls.company)

        cls.billing_manage = Permission.objects.get(codename="billing.manage")
        cls.users_view = Permission.objects.get(codename="users.view")

    def test_delegator_can_grant_held_permission_to_role(self):
        response = client_for(self.delegator, self.company).put(
            f"/api/authorization/roles/{self.viewer_role.pk}/permissions/",
            {"permission_ids": [Permission.objects.get(codename="roles.view").pk, self.users_view.pk]},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)

    def test_delegator_can_assign_role_whose_permissions_they_hold(self):
        response = client_for(self.delegator, self.company).patch(
            f"/api/memberships/members/{self.victim_membership.pk}/",
            {"role_ids": [self.viewer_role.pk]},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(MembershipRole.objects.filter(membership=self.victim_membership, role=self.viewer_role).exists())

    def test_owner_bypass_can_grant_any_permission(self):
        response = client_for(self.owner, self.company).put(
            f"/api/authorization/roles/{self.viewer_role.pk}/permissions/",
            {"permission_ids": [self.billing_manage.pk]},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)

    def test_delegator_can_remove_permission_it_does_not_hold(self):
        RolePermission.objects.get_or_create(role=self.viewer_role, permission=self.billing_manage)
        response = client_for(self.delegator, self.company).put(
            f"/api/authorization/roles/{self.viewer_role.pk}/permissions/",
            {"permission_ids": [Permission.objects.get(codename="roles.view").pk, self.users_view.pk]},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(RolePermission.objects.filter(role=self.viewer_role, permission=self.billing_manage).exists())


class InvitationEscalationTests(TestCase):
    """An inviter must not offer a role carrying permissions they do not hold."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_core_permissions", verbosity=0)

        cls.company = make_company("Invite Co")

        cls.inviter = make_user("inviter@escalation.test")
        cls.inviter_membership = make_membership(cls.inviter, cls.company)
        cls.inviter_role = make_role(cls.company, "inviter", ("users.invite", "roles.assign", "dashboard.view"))
        assign(cls.inviter_membership, cls.inviter_role)

        cls.billing_role = make_role(cls.company, "billing-role", ("billing.manage",))
        cls.dashboard_role = make_role(cls.company, "dashboard-role", ("dashboard.view",))

    def test_inviter_cannot_offer_role_with_unheld_permissions(self):
        response = client_for(self.inviter, self.company).post(
            "/api/invitations/",
            {"email": "newhire@escalation.test", "role_ids": [self.billing_role.pk]},
            format="json",
        )
        self.assertIn(response.status_code, REFUSED, response.content)
        self.assertIn(b"cannot grant permissions you do not hold", response.content)
        self.assertFalse(Invitation.objects.filter(email="newhire@escalation.test").exists())

    def test_inviter_can_offer_role_whose_permissions_they_hold(self):
        response = client_for(self.inviter, self.company).post(
            "/api/invitations/",
            {"email": "okhire@escalation.test", "role_ids": [self.dashboard_role.pk]},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
