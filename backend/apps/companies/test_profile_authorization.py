from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole

PROFILE = "/api/companies/profile/"
SELECT = "/api/memberships/select-company/"


def make_company(name):
    return Company.objects.create(name=name, business_email=f"{name.lower().replace(' ', '')}@example.com", status=Company.Status.ACTIVE)


def make_user(email):
    return User.objects.create_user(email=email, password="TestPassword123!")


def make_membership(user, company, role=CompanyMembership.Role.MEMBER):
    return CompanyMembership.objects.create(user=user, company=company, role=role, status=CompanyMembership.Status.ACTIVE)


def make_role(company, slug, codenames):
    role = CompanyRole.objects.create(company=company, name=slug.title(), slug=slug)
    for codename in codenames:
        RolePermission.objects.create(role=role, permission=Permission.objects.get(codename=codename))
    return role


def company_client(user, company):
    client = APIClient()
    client.force_authenticate(user=user, token={"company_id": company.pk})
    return client


class CompanyDetailsAuthorizationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_core_permissions", verbosity=0)

        cls.company = make_company("Profile Co")
        cls.other_company = make_company("Profile Other")

        cls.owner = make_user("owner@profile.test")
        make_membership(cls.owner, cls.company, CompanyMembership.Role.OWNER)

        cls.plain_member = make_user("plain@profile.test")
        make_membership(cls.plain_member, cls.company)

        view_role = make_role(cls.company, "profile-readers", ["company.settings.view"])
        cls.reader = make_user("reader@profile.test")
        MembershipRole.objects.create(membership=make_membership(cls.reader, cls.company), role=view_role)

        update_role = make_role(cls.company, "profile-editors", ["company.settings.update"])
        cls.editor = make_user("editor@profile.test")
        MembershipRole.objects.create(membership=make_membership(cls.editor, cls.company), role=update_role)

        cls.cross_reader = make_user("cross@profile.test")
        make_membership(cls.cross_reader, cls.company)
        other_role = make_role(cls.other_company, "other-readers", ["company.settings.view"])
        MembershipRole.objects.create(membership=make_membership(cls.cross_reader, cls.other_company), role=other_role)


class FullProfileReadTests(CompanyDetailsAuthorizationTests):
    def test_owner_reads_full_profile(self):
        response = company_client(self.owner, self.company).get(PROFILE)
        self.assertEqual(response.status_code, 200)
        self.assertIn("business_email", response.json())
        self.assertIn("phone", response.json())

    def test_ordinary_member_cannot_read_full_profile(self):
        response = company_client(self.plain_member, self.company).get(PROFILE)
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("business_email", response.content.decode())

    def test_settings_view_grants_full_profile_read(self):
        response = company_client(self.reader, self.company).get(PROFILE)
        self.assertEqual(response.status_code, 200)
        self.assertIn("business_email", response.json())

    def test_permission_in_another_company_does_not_grant_read(self):
        response = company_client(self.cross_reader, self.company).get(PROFILE)
        self.assertEqual(response.status_code, 403)


class SettingsUpdateTests(CompanyDetailsAuthorizationTests):
    def test_update_only_role_can_patch_and_receives_minimal_response(self):
        response = company_client(self.editor, self.company).patch(PROFILE, {"timezone": "Asia/Kolkata"}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"id": self.company.pk, "name": self.company.name})
        self.company.refresh_from_db()
        self.assertEqual(self.company.timezone, "Asia/Kolkata")

    def test_owner_patch_returns_full_profile(self):
        response = company_client(self.owner, self.company).patch(PROFILE, {"timezone": "Asia/Kolkata"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertIn("business_email", response.json())

    def test_settings_view_without_update_cannot_patch(self):
        response = company_client(self.reader, self.company).patch(PROFILE, {"timezone": "Asia/Kolkata"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_ordinary_member_cannot_patch(self):
        response = company_client(self.plain_member, self.company).patch(PROFILE, {"timezone": "Asia/Kolkata"}, format="json")
        self.assertEqual(response.status_code, 403)


class MinimalIdentityTests(CompanyDetailsAuthorizationTests):
    def test_company_selection_keeps_minimal_identity_for_members_without_profile_access(self):
        client = APIClient()
        client.force_authenticate(user=self.plain_member)

        response = client.post(SELECT, {"company_id": self.company.pk}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()["active_company"]), {"id", "name", "role"})
        self.assertNotIn("business_email", response.content.decode())
