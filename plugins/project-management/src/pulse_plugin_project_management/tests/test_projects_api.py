from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.plugin_manager.models import ModuleCatalog


class ProjectAPITests(APITestCase):
    def setUp(self):
        self.company = self.create_company("Pulse One")
        self.other_company = self.create_company("Pulse Two")
        self.owner = User.objects.create_user(email="owner@pulse.test", password="secret")
        self.member = User.objects.create_user(email="member@pulse.test", password="secret")
        self.owner_membership = self.membership(self.owner, self.company, CompanyMembership.Role.OWNER)
        self.member_membership = self.membership(self.member, self.company)
        self.other_membership = self.membership(self.member, self.other_company)
        ModuleCatalog.objects.create(
            key="project_management", name="Project Management", version="1.0",
            status=ModuleCatalog.Status.AVAILABLE, is_registered=True,
        )
        self.installation = CompanyModule.objects.create(
            company=self.company, module_key="project_management",
            status=CompanyModule.Status.INSTALLED, is_enabled=True,
            entitlement_type=CompanyModule.EntitlementType.FREE,
        )
        CompanyModule.objects.create(
            company=self.other_company, module_key="project_management",
            status=CompanyModule.Status.INSTALLED, is_enabled=True,
            entitlement_type=CompanyModule.EntitlementType.FREE,
        )
        for codename in (
            "project_management.projects.create",
            "project_management.projects.update",
            "project_management.projects.view_all",
            "project_management.members.manage",
            "project_management.members.view",
            "project_management.overview.view",
        ):
            Permission.objects.get_or_create(
                codename=codename,
                defaults={"name": codename, "module_key": "project_management",
                          "source": Permission.Source.PLUGIN, "is_active": True},
            )
        self.grant(self.member_membership, "project_management.projects.view_own")

    def create_company(self, name):
        return Company.objects.create(
            name=name, industry="Technology", business_email=f"{name.lower().replace(' ', '')}@pulse.test",
            phone="+911234567890", address_line_1="1 Test Road", city="Kannur",
            state="Kerala", postal_code="670001", country="India",
            status=Company.Status.ACTIVE,
        )

    def membership(self, user, company, role=CompanyMembership.Role.MEMBER):
        return CompanyMembership.objects.create(
            user=user, company=company, role=role, status=CompanyMembership.Status.ACTIVE,
        )

    def grant(self, membership, codename):
        permission, _ = Permission.objects.get_or_create(
            codename=codename,
            defaults={
                "name": codename, "module_key": "project_management",
                "source": Permission.Source.PLUGIN, "is_active": True,
            },
        )
        role, _ = CompanyRole.objects.get_or_create(
            company=membership.company, slug=f"test-{membership.pk}",
            defaults={"name": f"Test {membership.pk}"},
        )
        MembershipRole.objects.get_or_create(membership=membership, role=role)
        RolePermission.objects.get_or_create(role=role, permission=permission)

    def authenticate(self, user, company):
        self.client.force_authenticate(user=user, token={"company_id": company.pk})

    @property
    def projects_url(self):
        return "/api/plugins/project-management/projects/"

    def create_project(self, *, user=None, manager_id=None, **extra):
        self.authenticate(user or self.owner, self.company)
        return self.client.post(self.projects_url, {
            "name": "ERP rollout", "project_type": "internal",
            "manager_membership_id": manager_id, **extra,
        }, format="json")

    def test_owner_can_create_and_list_company_project(self):
        response = self.create_project(manager_id=self.owner_membership.pk)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["manager_membership_id"], self.owner_membership.pk)
        self.assertEqual(response.data["member_count"], 1)
        listing = self.client.get(self.projects_url)
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["count"], 1)

    def test_client_project_requires_client_reference(self):
        response = self.create_project(project_type="client")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("client_reference", response.data)

    def test_cross_company_manager_is_rejected(self):
        response = self.create_project(manager_id=self.other_membership.pk)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_view_own_does_not_expose_unrelated_company_project(self):
        created = self.create_project(manager_id=self.owner_membership.pk)
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.authenticate(self.member, self.company)
        listing = self.client.get(self.projects_url)
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["count"], 0)
        detail = self.client.get(f"{self.projects_url}{created.data['id']}/")
        self.assertEqual(detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_company_scope_isolation_and_module_gate(self):
        created = self.create_project(manager_id=self.owner_membership.pk)
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.authenticate(self.owner, self.other_company)
        response = self.client.get(f"{self.projects_url}{created.data['id']}/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.authenticate(self.owner, self.company)
        self.installation.is_enabled = False
        self.installation.save(update_fields=["is_enabled"])
        response = self.client.get(self.projects_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_member_can_only_see_a_project_after_membership_and_permission(self):
        created = self.create_project(manager_id=self.owner_membership.pk)
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.authenticate(self.member, self.company)
        detail_url = f"{self.projects_url}{created.data['id']}/"
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_404_NOT_FOUND)
        self.authenticate(self.owner, self.company)
        add = self.client.post(f"{detail_url}members/", {"membership_id": self.member_membership.pk}, format="json")
        self.assertEqual(add.status_code, status.HTTP_201_CREATED, add.data)
        self.authenticate(self.member, self.company)
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_200_OK)

    def test_project_manager_can_be_changed_to_another_active_member(self):
        created = self.create_project(manager_id=self.owner_membership.pk)
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        response = self.client.patch(
            f"{self.projects_url}{created.data['id']}/",
            {"manager_membership_id": self.member_membership.pk}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["manager_membership_id"], self.member_membership.pk)
        self.assertEqual(response.data["member_count"], 2)
