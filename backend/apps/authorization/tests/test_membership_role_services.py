    
from django.test import TestCase
from django.core.exceptions import ValidationError

from apps.authorization.models import CompanyRole
from apps.authorization.services.membership_roles import replace_membership_roles
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.accounts.models import User


class ReplaceMembershipRolesTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="employee@example.com",
            password="TestPassword123!",
        )

        self.company = self.create_company("Company One")
        self.other_company = self.create_company("Company Two")

        self.membership = CompanyMembership.objects.create(
            user=self.user,
            company=self.company,
            status=CompanyMembership.Status.ACTIVE,
        )

        # Delegating actor: an owner, so role assignments are authorised by the owner rule.
        self.actor_user = User.objects.create_user(
            email="owner@example.com",
            password="TestPassword123!",
        )
        CompanyMembership.objects.create(
            user=self.actor_user,
            company=self.company,
            role=CompanyMembership.Role.OWNER,
            status=CompanyMembership.Status.ACTIVE,
        )

        self.role_one = self.create_role(
            self.company,
            "HR Manager",
            "hr-manager",
        )

        self.role_two = self.create_role(
            self.company,
            "Payroll Manager",
            "payroll-manager",
        )

        self.role_three = self.create_role(
            self.company,
            "Employee",
            "employee",
        )

        self.other_company_role = self.create_role(
            self.other_company,
            "Other Company Admin",
            "other-company-admin",
        )

        self.protected_role = self.create_role(
            self.company,
            "Company Admin",
            "company-admin",
            is_protected=True,
        )

    def create_company(self, name):
        email_prefix = name.lower().replace(" ", "")

        return Company.objects.create(
            name=name,
            industry="Technology",
            business_email=f"{email_prefix}@example.com",
            phone="1234567890",
            address_line_1="123 Test Street",
            address_line_2="",
            city="Test City",
            state="Test State",
            postal_code="12345",
            country="India",
            status=Company.Status.ACTIVE,
        )

    def create_role(
        self,
        company,
        name,
        slug,
        is_protected=False,
    ):
        return CompanyRole.objects.create(
            company=company,
            name=name,
            slug=slug,
            is_system=is_protected,
            is_protected=is_protected,
        )

    def get_assigned_role_ids(self):
        return set(
            MembershipRole.objects.filter(
                membership=self.membership,
            ).values_list("role_id", flat=True)
        )

    def test_assign_multiple_roles(self):
        result = replace_membership_roles(
            membership=self.membership,
            actor_user=self.actor_user,
            role_ids=[
                self.role_one.id,
                self.role_two.id,
            ],
        )

        self.assertEqual(len(result), 2)

        self.assertEqual(
            self.get_assigned_role_ids(),
            {
                self.role_one.id,
                self.role_two.id,
            },
        )

    def test_replace_existing_roles(self):
        MembershipRole.objects.create(
            membership=self.membership,
            role=self.role_one,
        )

        MembershipRole.objects.create(
            membership=self.membership,
            role=self.role_two,
        )

        replace_membership_roles(
            membership=self.membership,
            actor_user=self.actor_user,
            role_ids=[self.role_three.id],
        )

        self.assertEqual(
            self.get_assigned_role_ids(),
            {self.role_three.id},
        )

    def test_remove_all_roles(self):
        MembershipRole.objects.create(
            membership=self.membership,
            role=self.role_one,
        )

        replace_membership_roles(
            membership=self.membership,
            actor_user=self.actor_user,
            role_ids=[],
        )

        self.assertEqual(
            self.get_assigned_role_ids(),
            set(),
        )

    def test_reject_role_from_another_company(self):
        with self.assertRaises(ValidationError):
            replace_membership_roles(
                membership=self.membership,
                actor_user=self.actor_user,
                role_ids=[self.other_company_role.id],
            )

        self.assertEqual(
            self.get_assigned_role_ids(),
            set(),
        )

    def test_reject_protected_role_assignment(self):
        with self.assertRaises(ValidationError):
            replace_membership_roles(
                membership=self.membership,
                actor_user=self.actor_user,
                role_ids=[self.protected_role.id],
            )

        self.assertEqual(
            self.get_assigned_role_ids(),
            set(),
        )

    def test_reject_modifying_membership_with_protected_role(self):
        MembershipRole.objects.create(
            membership=self.membership,
            role=self.protected_role,
        )

        with self.assertRaises(ValidationError):
            replace_membership_roles(
                membership=self.membership,
                actor_user=self.actor_user,
                role_ids=[self.role_one.id],
            )

        self.assertEqual(
            self.get_assigned_role_ids(),
            {self.protected_role.id},
        )

    def test_reject_nonexistent_role_id(self):
        nonexistent_id = 999999

        with self.assertRaises(ValidationError):
            replace_membership_roles(
                membership=self.membership,
                actor_user=self.actor_user,
                role_ids=[nonexistent_id],
            )

        self.assertEqual(
            self.get_assigned_role_ids(),
            set(),
        )

    def test_reject_invalid_role_ids(self):
        invalid_role_ids = [
            0,
            -1,
            "invalid",
            True,
        ]

        for role_id in invalid_role_ids:
            with self.subTest(role_id=role_id):
                with self.assertRaises(ValidationError):
                    replace_membership_roles(
                        membership=self.membership,
                        actor_user=self.actor_user,
                        role_ids=[role_id],
                    )

        self.assertEqual(
            self.get_assigned_role_ids(),
            set(),
        )
